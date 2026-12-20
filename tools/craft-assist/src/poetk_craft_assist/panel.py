"""The widgets of the Craft assist panel."""

import re
from collections.abc import Sequence
from functools import partial
from itertools import chain
from pathlib import Path
from typing import override

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from poetk import game_data, theme
from poetk_craft_assist.crafts import Category, Craft, Crafts
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.omens import EFFECTS, exclude_each_other
from poetk_craft_assist.outcomes import outcomes_of, still_rolls
from poetk_craft_assist.reforging import is_mark, targets_of
from poetk_craft_assist.results import (
    ABOUT_ESTIMATES,
    Family,
    Outcomes,
    OwnMod,
    Tier,
)

ICONS = Path(__file__).with_name("icons")

LIST_WIDTH = 380
"""How wide the list of outcomes is, until the user resizes the panel."""

LIST_HEIGHT = 240
"""How tall the list gets before it scrolls, in a panel of its own size."""

PICTURE_SIZE = 28
"""How big the currency is."""

TAB_PICTURE_SIZE = 32
RANK_SIZE = 11
DISABLED_ALPHA = 100
"""How much of a disabled picture shows, up to 255."""
CRAFTS_IN_A_ROW = 10
INDENT = 14

MOD_COLUMN, KIND_COLUMN, CHANCE_COLUMN = range(3)

LOWEST_CHANCE = 0.001
"""Lower chances all look the same."""

STILL_ROLLS = "What can still roll"
SHARES = (
    "The mods that go together with those on the item. Each chance is the one among "
    "the prefixes or among the suffixes."
)
NOTHING_WORKS = "Nothing can change this item."
PICK_ONE = "Click a currency to see what it can do to the item."
ONLY_DESCRIBED = (
    "Craft assist doesn't know what this can do to the item. Its tooltip has what the "
    "game says about it."
)

_RANKS = {"Greater": "II", "Perfect": "III"}
"""What marks better currency, by the first word of its name. Its pictures often look
the same as those of the normal one."""

_CURRENCY = "Metadata/Items/Currency/"
_TAB_PICTURES = {
    Category.STANDARD: f"{_CURRENCY}CurrencyAddModToRare",
    Category.ABYSS: f"{_CURRENCY}AbyssalBenchTicketWeapon",
    Category.ESSENCES: f"{_CURRENCY}CurrencyGreaterEssenceLife",
    Category.ALLOYS: f"{_CURRENCY}CurrencyVerisiumAlloy1",
    Category.MARKS: f"{_CURRENCY}ConquerorsReforgeWeaponHigh",
    Category.OTHER: f"{_CURRENCY}CurrencyJewelleryQualityLife",
}
"""The item whose picture stands for each category."""

_PLURALS = {"prefix": "prefixes", "suffix": "suffixes"}

_NUMBER = re.compile(r"\([\d.-]+\)|\d+(?:\.\d+)?")
"""A number in the text of a mod, or a range of them."""

_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def _list_style(colors: theme.Theme) -> str:
    return f"""
QTreeWidget {{
    background: transparent;
    color: {colors.text};
    border: none;
    outline: 0;
}}
QTreeWidget::item {{ padding: 2px 4px; }}
QTreeWidget::item:hover {{
    background-color: {theme.translucent(colors.accent, 50)};
}}
"""


def _craft_style(colors: theme.Theme) -> str:
    return f"""
QToolButton {{
    background: transparent;
    color: {colors.text};
    border: 1px solid transparent;
    border-radius: 3px;
    padding: 1px;
}}
QToolButton:hover {{ background-color: {theme.translucent(colors.accent, 50)}; }}
QToolButton:checked {{
    background-color: {theme.translucent(colors.accent, 90)};
    border-color: {colors.accent};
}}
QToolButton#tab {{
    border-radius: 0;
    border-bottom: 2px solid {theme.translucent(colors.accent, 60)};
    padding: 2px 6px;
}}
QToolButton#tab:checked {{
    background-color: {theme.translucent(colors.accent, 40)};
    border-color: transparent transparent {colors.accent} transparent;
}}
"""


class ItemView(QWidget):
    """An item: its name, what it is, its mods and the room for more."""

    def __init__(self) -> None:
        """Create the view, without an item yet."""
        super().__init__()
        self.name = QLabel()
        theme.style_heading(self.name)
        self.summary = QLabel()
        self.room = QLabel()
        theme.style_dim(self.room)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.name)
        layout.addWidget(self.summary)
        self._mods = QGridLayout()
        self._mods.setHorizontalSpacing(12)
        self._mods.setColumnStretch(1, 1)
        layout.addLayout(self._mods)
        self._labels: list[tuple[QLabel, QLabel]] = []
        layout.addWidget(self.room)

    @property
    def mods(self) -> Sequence[tuple[str, str]]:
        """What each mod is, like *Prefix T1*, and its text."""
        return [(kind.text(), text.text()) for kind, text in self._labels]

    def show_item(self, copied: CopiedItem) -> None:
        """Show ``copied`` instead of the item before."""
        self.name.setText(copied.name)
        self.summary.setText(_summary(copied.item))
        self._clear_mods()
        for row, mod in enumerate(copied.mods):
            kind = QLabel(_kind(mod))
            theme.style_dim(kind)
            text = QLabel(mod.text)
            text.setTextFormat(Qt.TextFormat.PlainText)
            text.setWordWrap(True)
            self._mods.addWidget(kind, row, 0, Qt.AlignmentFlag.AlignTop)
            self._mods.addWidget(text, row, 1)
            self._labels.append((kind, text))
        room = _room(copied.item)
        self.room.setText(room)
        self.room.setVisible(bool(room))

    def _clear_mods(self) -> None:
        for label in chain.from_iterable(self._labels):
            self._mods.removeWidget(label)
            label.hide()
            label.deleteLater()
        self._labels.clear()


def _summary(item: game_data.Item) -> str:
    parts = [f"{item.rarity} {item.base.name}", f"item level {item.level}"]
    states = {
        "unidentified": not item.identified,
        "corrupted": item.corrupted,
        "sanctified": item.sanctified,
        "mirrored": item.mirrored,
    }
    return ", ".join([*parts, *(state for state, applies in states.items() if applies)])


def _kind(copied: CopiedMod) -> str:
    """What a mod is, like *Crafted suffix T3*."""
    mod = copied.mod
    words = [
        *(["fractured"] if mod.fractured else []),
        *(["desecrated"] if mod.desecrated else []),
        *(["crafted"] if mod.crafted else []),
        mod.mod.kind,
    ]
    name = " ".join(words).capitalize()
    return name if copied.tier is None else f"{name} T{copied.tier}"


def _room(item: game_data.Item) -> str:
    """Which mods still fit, for items whose mods can change."""
    if (
        item.rarity not in (game_data.Rarity.MAGIC, game_data.Rarity.RARE)
        or not item.identified
    ):
        return ""
    if item.corrupted or item.sanctified or item.mirrored:
        return ""
    room = {kind: item.room_for(kind) for kind in sorted(item.free_affixes())}
    if not room:
        return "No room for more mods."
    mods = [
        f"a {kind}" if count == 1 else f"{count} {_PLURALS[kind]}"
        for kind, count in room.items()
    ]
    return f"Room for {' and '.join(mods)}."


class _CraftButton(QToolButton):
    """A currency, an essence or an omen to pick, with its rank in the corner."""

    def __init__(
        self, used: game_data.Currency | game_data.Essence | game_data.Omen
    ) -> None:
        super().__init__()
        is_currency = isinstance(used, game_data.Currency)
        self._rank = _RANKS.get(used.name.split()[0], "") if is_currency else ""
        self.setCheckable(True)
        self.setText(used.name)  # Shown if there is no picture.
        self.setIcon(_picture(used.id))
        self.setIconSize(QSize(PICTURE_SIZE, PICTURE_SIZE))
        self.setToolTip(_description(used))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        font = self.font()
        font.setPixelSize(RANK_SIZE)
        font.setBold(True)
        painter = QPainter(self)
        painter.setFont(font)
        corner = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom
        painter.drawText(self.rect().adjusted(0, 0, -3, -1), corner, self._rank)
        painter.end()


def _description(
    used: game_data.Currency | game_data.Essence | game_data.Omen,
) -> str:
    """The name of ``used`` and what the game says about it, also its levels."""
    lines = [used.name, used.description]
    if isinstance(used, game_data.Currency):
        if used.min_mod_level is not None:
            lines.append(f"Minimum modifier level: {used.min_mod_level}")
        if used.max_item_level is not None:
            lines.append(f"Maximum item level: {used.max_item_level}")
    return "\n".join(lines)


class CraftPicker(QWidget):
    """The currency and the essences that work on an item, to pick one of them.

    Each category is a tab, with its currency below. All of it are pictures, like in
    the game's stash, with the name and the game's description in the tooltip.
    Clicking the picked currency again picks none.
    """

    picked_changed = Signal()

    def __init__(self) -> None:
        """Create the picker, without anything to pick yet."""
        super().__init__()
        self.tabs = {category: self._tab(category) for category in Category}
        """The tabs, of which those that have nothing for the item are disabled."""
        self.buttons: dict[str, QToolButton] = {}
        """The currency of all tabs, by the id of the currency or essence."""
        self._crafts: dict[str, Craft] = {}
        self._category = Category.STANDARD
        self._pages: dict[Category, QWidget] = {}
        self.heading = QLabel()
        """Names the open tab."""
        theme.style_dim(self.heading)
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        for tab in self.tabs.values():
            tabs.addWidget(tab)
        tabs.addStretch()
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.addLayout(tabs)
        self._layout.addWidget(self.heading)
        theme.style(self, _craft_style)

    @property
    def category(self) -> Category:
        """The open tab."""
        return self._category

    @category.setter
    def category(self, category: Category) -> None:
        self._category = category
        self.heading.setText(category)
        for other, tab in self.tabs.items():
            tab.setChecked(other is category)
        for other, page in self._pages.items():
            page.setVisible(other is category)

    @property
    def picked(self) -> Craft | None:
        """What the player picked, also if another tab is open."""
        return next(
            (
                self._crafts[id]
                for id, button in self.buttons.items()
                if button.isChecked()
            ),
            None,
        )

    def show_crafts(self, crafts: Crafts) -> None:
        """Show ``crafts`` instead of those before.

        The open tab and the picked currency stay, unless ``crafts`` don't have them.
        """
        picked = self.picked
        for page in self._pages.values():
            self._layout.removeWidget(page)
            page.hide()
            page.deleteLater()
        self._crafts.clear()
        self.buttons.clear()
        self._pages = {
            category: self._page(found) for category, found in crafts.items()
        }
        for category, tab in self.tabs.items():
            tab.setEnabled(category in self._pages)
        if self._category in self._pages:
            self.category = self._category
        else:
            self.category = next(iter(self._pages), Category.STANDARD)
        if picked is not None and picked.used.id in self.buttons:
            self.buttons[picked.used.id].setChecked(True)

    def _tab(self, category: Category) -> QToolButton:
        tab = QToolButton()
        tab.setObjectName("tab")
        tab.setCheckable(True)
        tab.setIcon(_picture(_TAB_PICTURES[category]))
        tab.setIconSize(QSize(TAB_PICTURE_SIZE, TAB_PICTURE_SIZE))
        _fade_if_disabled(tab)
        tab.setToolTip(category)
        tab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        tab.clicked.connect(partial(self._open, category))
        return tab

    def _open(self, category: Category) -> None:
        self.category = category

    def _page(self, crafts: Sequence[Craft]) -> QWidget:
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(2)
        grid.setColumnStretch(CRAFTS_IN_A_ROW, 1)
        for index, craft in enumerate(crafts):
            grid.addWidget(self._button(craft), *divmod(index, CRAFTS_IN_A_ROW))
        self._layout.addWidget(page)
        return page

    def _button(self, craft: Craft) -> QToolButton:
        used = craft.used
        button = _CraftButton(used)
        button.clicked.connect(partial(self._clicked, used.id))
        self._crafts[used.id] = craft
        self.buttons[used.id] = button
        return button

    def _clicked(self, clicked: str) -> None:
        for used_id, button in self.buttons.items():
            if used_id != clicked:
                button.setChecked(False)
        self.picked_changed.emit()


def _picture(item_id: str) -> QIcon:
    path = game_data.picture(item_id)
    return QIcon() if path is None else QIcon(str(path))


def _fade_if_disabled(button: QToolButton) -> None:
    """Make the picture of ``button`` faint while it is disabled.

    Qt only makes it gray, which can be brighter than the dark pictures of omens.
    """
    icon = button.icon()
    gray = icon.pixmap(button.iconSize(), QIcon.Mode.Disabled)
    painter = QPainter(gray)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    painter.fillRect(gray.rect(), QColor(0, 0, 0, DISABLED_ALPHA))
    painter.end()
    icon.addPixmap(gray, QIcon.Mode.Disabled)
    button.setIcon(icon)


class OutcomeList(QTreeWidget):
    """The mods that an item can lose and get, with how likely each is.

    The tiers of a mod are below it, and show when it is expanded. The tooltip of a
    chance that is an estimate says where it comes from.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.setHeaderHidden(True)
        self.setIndentation(INDENT)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.style(self, _list_style)
        self.setColumnCount(3)
        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(MOD_COLUMN, QHeaderView.ResizeMode.Stretch)
        for column in (KIND_COLUMN, CHANCE_COLUMN):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)

    def show_outcomes(self, outcomes: Outcomes) -> None:
        """Show ``outcomes`` instead of those before."""
        self.clear()
        about = " ".join(note for note in outcomes.notes if note in ABOUT_ESTIMATES)
        for group in outcomes.groups:
            unknown = "?" if group.measured else ""
            rows = [_result_row(result, unknown, about) for result in group.results]
            self._add_group(group.title, rows)
        self.scrollToTop()

    def _add_group(self, title: str, rows: Sequence[QTreeWidgetItem]) -> None:
        group = QTreeWidgetItem([title])
        font = self.font()
        font.setBold(True)
        group.setFont(0, font)
        self.addTopLevelItem(group)
        group.addChildren(rows)
        group.setExpanded(True)

    @override
    def sizeHint(self) -> QSize:
        """As big as the list is, until the user resizes the panel."""
        return QSize(LIST_WIDTH, LIST_HEIGHT)

    @override
    def minimumSizeHint(self) -> QSize:
        """A small box, as the rest scrolls."""
        return QSize(theme.MIN_TEXT_WIDTH, theme.MIN_TEXT_HEIGHT)


def _result_row(result: OwnMod | Family, unknown: str, about: str) -> QTreeWidgetItem:
    """A row for ``result``, with ``unknown`` in place of chances nobody knows.

    The tooltip of chances that are estimates says something ``about`` them.
    """
    if isinstance(result, OwnMod):  # Its chance is exact.
        mod = result.mod
        return _chance_row(mod.text, mod.mod.mod.kind, result.chance, unknown)
    best = _mod_text(result.tiers[0].mod)
    if len(result.tiers) == 1:
        return _chance_row(best, result.kind, result.chance, unknown, about)
    text = _NUMBER.sub("#", best)
    row = _chance_row(text, result.kind, result.chance, unknown, about)
    row.addChildren([_tier_row(tier, unknown, about) for tier in result.tiers])
    return row


def _tier_row(tier: Tier, unknown: str, about: str) -> QTreeWidgetItem:
    number = "" if tier.number is None else f"T{tier.number}"
    return _chance_row(_mod_text(tier.mod), number, tier.chance, unknown, about)


def _chance_row(
    text: str, kind: str, chance: float | None, unknown: str, about: str = ""
) -> QTreeWidgetItem:
    shown = unknown if chance is None else format_chance(chance)
    row = QTreeWidgetItem([text, kind, shown])
    row.setToolTip(MOD_COLUMN, text)  # The column can be too narrow for it.
    row.setToolTip(CHANCE_COLUMN, about)
    row.setTextAlignment(CHANCE_COLUMN, _RIGHT)
    return row


def _mod_text(mod: game_data.Mod) -> str:
    return "\n".join(line.text for line in mod.lines)


def format_chance(chance: float) -> str:
    """``chance``, from 0 to 1, in percent."""
    if chance < LOWEST_CHANCE:
        return f"<{LOWEST_CHANCE:.1%}"
    return f"{chance:.1%}"


class OmenPicker(QWidget):
    """The omens that change what a currency does, to pick some of them.

    They are pictures, like in `CraftPicker`. Those that don't work together with the
    picked ones are disabled.
    """

    picked_changed = Signal()

    def __init__(self) -> None:
        """Create the picker, without any omens yet."""
        super().__init__()
        self.heading = QLabel()
        """Names the picked omens."""
        self.heading.setWordWrap(True)
        theme.style_dim(self.heading)
        self.buttons: dict[str, QToolButton] = {}
        """The buttons, by the omen's id."""
        self._omens: dict[str, game_data.Omen] = {}
        self._grid = QGridLayout()
        self._grid.setSpacing(2)
        self._grid.setColumnStretch(CRAFTS_IN_A_ROW, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.heading)
        layout.addLayout(self._grid)
        theme.style(self, _craft_style)

    @property
    def picked(self) -> Sequence[str]:
        """The ids of the omens that the player picked."""
        return [omen for omen, button in self.buttons.items() if button.isChecked()]

    def show_omens(self, omens: Sequence[game_data.Omen]) -> None:
        """Show ``omens`` instead of those before. The picked ones stay if they can."""
        picked = self.picked
        for button in self.buttons.values():
            self._grid.removeWidget(button)
            button.hide()
            button.deleteLater()
        self._omens = {omen.id: omen for omen in omens}
        self.buttons = {omen.id: _CraftButton(omen) for omen in omens}
        for index, (omen, button) in enumerate(self.buttons.items()):
            _fade_if_disabled(button)
            button.setChecked(omen in picked)
            button.clicked.connect(self._clicked)
            self._grid.addWidget(button, *divmod(index, CRAFTS_IN_A_ROW))
        self._show_picked()
        self.setVisible(bool(omens))

    def _clicked(self) -> None:
        self._show_picked()
        self.picked_changed.emit()

    def _show_picked(self) -> None:
        picked = [self._omens[omen] for omen in self.picked]
        names = ", ".join(omen.name.removeprefix("Omen of ") for omen in picked)
        self.heading.setText(f"Omens: {names}" if picked else "Omens")
        for omen_id, button in self.buttons.items():
            omen = self._omens[omen_id]
            others = [
                other.name
                for other in picked
                if other is not omen and exclude_each_other(omen_id, other.id)
            ]
            button.setEnabled(not others)
            why = [f"Doesn't work together with the {name}." for name in others]
            button.setToolTip("\n".join([_description(omen), *why]))


class OutcomeView(QWidget):
    """What a currency or an essence can do to the item.

    The player can pick the omens that change it. Where the player chooses which mod
    it changes, there is a list of these.
    """

    def __init__(self) -> None:
        """Create the view, without anything to show yet."""
        super().__init__()
        self.name = QLabel()
        theme.style_heading(self.name)
        self.description = QLabel(SHARES)
        """Explains the chances of what can still roll."""
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        self.description.setWordWrap(True)
        self.omens = OmenPicker()
        self.omens.picked_changed.connect(lambda: self._update())
        self.target = QComboBox()
        """The mod that the player chooses, with the `CopiedMod` as its data."""
        # A long mod doesn't make the panel wider.
        self.target.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.target.activated.connect(lambda: self._update())
        self.list = OutcomeList()
        self.note = QLabel()
        """Says what to know about the outcomes."""
        self.note.setWordWrap(True)
        theme.style_dim(self.note)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.name)
        layout.addWidget(self.description)
        layout.addWidget(self.omens)
        layout.addWidget(self.target)
        layout.addWidget(self.list)
        layout.addWidget(self.note)

    def show_craft(self, craft: Craft, copied: CopiedItem) -> None:
        """Show what ``craft`` can do to ``copied``.

        Omens stay picked if they work with it too, to compare different currency.
        """
        self.name.setText(craft.used.name)
        self.description.hide()
        self.omens.show_omens([omen for omen in craft.omens if omen.id in EFFECTS])
        targets = targets_of(craft.used, copied) if is_mark(craft.used) else ()
        self._show_targets(targets)

        def update() -> None:
            target = self.target.currentData()
            picked = self.omens.picked
            self._show_outcomes(outcomes_of(craft.used, copied, picked, target))

        self._update = update
        update()

    def show_rolls(self, outcomes: Outcomes) -> None:
        """Show ``outcomes``, which are the mods that the item can still get."""
        self.name.setText(STILL_ROLLS)
        self.description.show()
        self.omens.show_omens(())
        self._show_targets(())
        self._show_outcomes(outcomes)

    def _show_targets(self, targets: Sequence[CopiedMod]) -> None:
        self.target.clear()
        for mod in targets:
            text = mod.text.replace("\n", ", ")
            self.target.addItem(f"{_kind(mod)}: {text}", mod)
        self.target.setVisible(bool(targets))

    def _show_outcomes(self, outcomes: Outcomes | None) -> None:
        """Show ``outcomes``, or that they aren't known."""
        if outcomes is not None:
            self.list.show_outcomes(outcomes)
        self.list.setVisible(outcomes is not None)
        notes = (ONLY_DESCRIBED,) if outcomes is None else outcomes.notes
        note = " ".join(note for note in notes if note not in ABOUT_ESTIMATES)
        self.note.setText(note)
        self.note.setVisible(bool(note))


class CraftView(QWidget):
    """An item, what can be used on it, and what the picked one of these can do.

    As long as the player picked nothing, it shows what the item can still get.
    """

    def __init__(self) -> None:
        """Create the view, hidden until there is an item."""
        super().__init__()
        self.item = ItemView()
        self.crafts = CraftPicker()
        self.note = QLabel()
        """Says what to do as long as nothing is picked."""
        theme.style_dim(self.note)
        self.outcomes = OutcomeView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.item)
        layout.addWidget(self.crafts)
        layout.addWidget(self.note)
        layout.addWidget(self.outcomes)
        self._copied: CopiedItem | None = None
        self.crafts.picked_changed.connect(self._show_outcomes)
        self.hide()

    def show_item(self, copied: CopiedItem, crafts: Crafts) -> None:
        """Show ``copied`` and the ``crafts`` that work on it.

        What the player picked stays picked if it works on this item too, as the
        same item is read again after each step.
        """
        self._copied = copied
        self.item.show_item(copied)
        self.crafts.show_crafts(crafts)
        self.crafts.setVisible(bool(self.crafts.buttons))
        self.note.setText(PICK_ONE if self.crafts.buttons else NOTHING_WORKS)
        self._show_outcomes()
        self.show()

    def _show_outcomes(self) -> None:
        assert self._copied is not None  # Only its crafts can be picked.
        picked = self.crafts.picked
        self.note.setVisible(picked is None)
        if picked is not None:
            self.outcomes.show_craft(picked, self._copied)
            self.outcomes.show()
            return
        rolls = still_rolls(self._copied)
        if rolls is not None:
            self.outcomes.show_rolls(rolls)
        self.outcomes.setVisible(rolls is not None)

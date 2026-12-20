"""The widgets of the Craft assist panel."""

from collections.abc import Sequence
from itertools import chain
from typing import override

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QLabel,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from poetk import game_data, theme
from poetk_craft_assist.crafts import Craft, Crafts
from poetk_craft_assist.item_text import CopiedItem, CopiedMod

LIST_WIDTH = 380
"""How wide the list of crafts is, until the user resizes the panel."""

LIST_HEIGHT = 320
"""How tall the list gets before it scrolls, in a panel of its own size."""

PICTURE_SIZE = 24

NOTHING_WORKS = "Nothing can change this item."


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
    kinds = [f"a {kind}" for kind in sorted(item.free_affixes())]
    if not kinds:
        return "No room for more mods."
    return f"Room for {' and '.join(kinds)}."


class CraftList(QTreeWidget):
    """What can be used on an item, in groups, with the omens for each.

    The omens are below what they change, and show when it is expanded. The
    game's description of everything is in its tooltip.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.setHeaderHidden(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(PICTURE_SIZE, PICTURE_SIZE))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.style(self, _list_style)

    def show_crafts(self, crafts: Crafts) -> None:
        """Show ``crafts`` instead of those before."""
        self.clear()
        self._add_group("Currency", crafts.currency)
        self._add_group("Essences and alloys", crafts.essences)
        self.scrollToTop()

    def _add_group(self, title: str, crafts: Sequence[Craft]) -> None:
        if not crafts:
            return
        group = QTreeWidgetItem([f"{title} ({len(crafts)})"])
        font = self.font()
        font.setBold(True)
        group.setFont(0, font)
        self.addTopLevelItem(group)
        for craft in crafts:
            row = _row(craft.used)
            group.addChild(row)
            row.addChildren([_row(omen) for omen in craft.omens])
        group.setExpanded(True)

    @override
    def sizeHint(self) -> QSize:
        """As big as the list is, until the user resizes the panel."""
        return QSize(LIST_WIDTH, LIST_HEIGHT)

    @override
    def minimumSizeHint(self) -> QSize:
        """A small box, as the rest scrolls."""
        return QSize(theme.MIN_TEXT_WIDTH, theme.MIN_TEXT_HEIGHT)


def _row(
    used: game_data.Currency | game_data.Essence | game_data.Omen,
) -> QTreeWidgetItem:
    row = QTreeWidgetItem([used.name])
    row.setToolTip(0, used.description)
    picture = game_data.picture(used.id)
    if picture is not None:
        row.setIcon(0, QIcon(str(picture)))
    return row


class CraftView(QWidget):
    """An item, and what can be used on it."""

    def __init__(self) -> None:
        """Create the view, hidden until there is an item."""
        super().__init__()
        self.item = ItemView()
        self.crafts = CraftList()
        self.note = QLabel(NOTHING_WORKS)
        """Shown instead of an empty list."""
        theme.style_dim(self.note)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.item)
        layout.addWidget(self.crafts, 1)
        layout.addWidget(self.note)
        self.hide()

    def show_item(self, copied: CopiedItem, crafts: Crafts) -> None:
        """Show ``copied`` and the ``crafts`` that work on it."""
        self.item.show_item(copied)
        self.crafts.show_crafts(crafts)
        any_crafts = bool(crafts.currency or crafts.essences)
        self.crafts.setVisible(any_crafts)
        self.note.setVisible(not any_crafts)
        self.show()

"""The widgets of the Craft assist panel."""

import re
from collections.abc import Sequence
from functools import partial
from itertools import chain
from pathlib import Path
from typing import override

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from poetk import game_data, icon_button, theme
from poetk_craft_assist.crafts import Craft, Crafts
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.omens import EFFECTS, exclude_each_other
from poetk_craft_assist.outcomes import outcomes_of, still_rolls
from poetk_craft_assist.reforging import is_mark, targets_of
from poetk_craft_assist.results import Family, Outcomes, OwnMod, Tier

ICONS = Path(__file__).with_name("icons")

LIST_WIDTH = 380
"""How wide the list of crafts is, until the user resizes the panel."""

LIST_HEIGHT = 320
"""How tall the list gets before it scrolls, in a panel of its own size."""

PICTURE_SIZE = 24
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
ONLY_DESCRIBED = "Craft assist only knows what the game says about this."

_PLURALS = {"prefix": "prefixes", "suffix": "suffixes"}

_NUMBER = re.compile(r"\([\d.-]+\)|\d+(?:\.\d+)?")
"""A number in the text of a mod, or a range of them."""

_CRAFT_ROLE = Qt.ItemDataRole.UserRole
"""Where a row keeps the id of its currency or essence, also that of an omen."""

_OMEN_ROLE = Qt.ItemDataRole.UserRole + 1
"""Where the row of an omen keeps the omen's id."""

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


class _Tree(QTreeWidget):
    """A list with groups, which scrolls."""

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self.setIndentation(INDENT)
        self.setExpandsOnDoubleClick(False)  # A click already does something.
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(PICTURE_SIZE, PICTURE_SIZE))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.style(self, _list_style)

    def add_group(self, title: str, rows: Sequence[QTreeWidgetItem]) -> None:
        """Add ``rows`` below ``title``, unless there are none."""
        if not rows:
            return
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


class CraftList(_Tree):
    """What can be used on an item, in groups, with the omens for each.

    The omens are below what they change, and show when it is expanded. The
    game's description of everything is in its tooltip. Clicking a currency or
    an essence sends `craft_clicked` with it and `None`, and clicking an omen
    with what it changes and the id of the omen.
    """

    craft_clicked = Signal(object, object)

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self._crafts: dict[str, Craft] = {}
        self.itemClicked.connect(self._clicked)

    def show_crafts(self, crafts: Crafts) -> None:
        """Show ``crafts`` instead of those before."""
        self.clear()
        self._crafts = {
            craft.used.id: craft for craft in (*crafts.currency, *crafts.essences)
        }
        for title, group in (
            ("Currency", crafts.currency),
            ("Essences and alloys", crafts.essences),
        ):
            rows = [_craft_row(craft) for craft in group]
            self.add_group(f"{title} ({len(rows)})", rows)
        self.scrollToTop()

    def _clicked(self, row: QTreeWidgetItem) -> None:
        craft = self._crafts.get(row.data(0, _CRAFT_ROLE))
        if craft is not None:  # The titles of the groups have none.
            self.craft_clicked.emit(craft, row.data(0, _OMEN_ROLE))


def _craft_row(craft: Craft) -> QTreeWidgetItem:
    row = _row(craft.used)
    row.setData(0, _CRAFT_ROLE, craft.used.id)
    for omen in craft.omens:
        child = _row(omen)
        child.setData(0, _CRAFT_ROLE, craft.used.id)
        child.setData(0, _OMEN_ROLE, omen.id)
        row.addChild(child)
    return row


def _row(
    used: game_data.Currency | game_data.Essence | game_data.Omen,
) -> QTreeWidgetItem:
    row = QTreeWidgetItem([used.name])
    row.setToolTip(0, used.description)
    picture = game_data.picture(used.id)
    if picture is not None:
        row.setIcon(0, QIcon(str(picture)))
    return row


class OutcomeList(_Tree):
    """The mods that an item can lose and get, with how likely each is.

    The tiers of a mod are below it, and show when it is expanded.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.setColumnCount(3)
        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(MOD_COLUMN, QHeaderView.ResizeMode.Stretch)
        for column in (KIND_COLUMN, CHANCE_COLUMN):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)

    def show_outcomes(self, outcomes: Outcomes) -> None:
        """Show ``outcomes`` instead of those before."""
        self.clear()
        for group in outcomes.groups:
            unknown = "?" if group.measured else ""
            rows = [_result_row(result, unknown) for result in group.results]
            self.add_group(group.title, rows)
        self.scrollToTop()


def _result_row(result: OwnMod | Family, unknown: str) -> QTreeWidgetItem:
    """A row for ``result``, with ``unknown`` in place of chances nobody knows."""
    if isinstance(result, OwnMod):
        mod = result.mod
        return _chance_row(mod.text, mod.mod.mod.kind, result.chance, unknown)
    best = _mod_text(result.tiers[0].mod)
    if len(result.tiers) == 1:
        return _chance_row(best, result.kind, result.chance, unknown)
    row = _chance_row(_NUMBER.sub("#", best), result.kind, result.chance, unknown)
    row.addChildren([_tier_row(tier, unknown) for tier in result.tiers])
    return row


def _tier_row(tier: Tier, unknown: str) -> QTreeWidgetItem:
    number = "" if tier.number is None else f"T{tier.number}"
    return _chance_row(_mod_text(tier.mod), number, tier.chance, unknown)


def _chance_row(
    text: str, kind: str, chance: float | None, unknown: str
) -> QTreeWidgetItem:
    shown = unknown if chance is None else format_chance(chance)
    row = QTreeWidgetItem([text, kind, shown])
    row.setToolTip(MOD_COLUMN, text)  # The column can be too narrow for it.
    row.setTextAlignment(CHANCE_COLUMN, _RIGHT)
    return row


def _mod_text(mod: game_data.Mod) -> str:
    return "\n".join(line.text for line in mod.lines)


def format_chance(chance: float) -> str:
    """``chance``, from 0 to 1, in percent."""
    if chance < LOWEST_CHANCE:
        return f"<{LOWEST_CHANCE:.1%}"
    return f"{chance:.1%}"


class OutcomeView(QWidget):
    """What a currency or an essence can do to the item.

    The omens that change it can be ticked. Ticking one unticks those that it
    doesn't work together with. Where the player chooses which mod it changes,
    there is a list of these.
    """

    def __init__(self) -> None:
        """Create the view, without anything to show yet."""
        super().__init__()
        self.back = icon_button(ICONS / "back.svg", "Back to the list")
        self.name = QLabel()
        theme.style_heading(self.name)
        self.description = QLabel()
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        self.description.setWordWrap(True)
        self._omens = QVBoxLayout()
        self.omens: dict[str, QCheckBox] = {}
        """The boxes for the omens, by the omen's id."""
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
        head = QHBoxLayout()
        head.addWidget(self.back)
        head.addWidget(self.name, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(head)
        layout.addWidget(self.description)
        layout.addLayout(self._omens)
        layout.addWidget(self.target)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.note)

    def show_craft(
        self, craft: Craft, copied: CopiedItem, omen: str | None = None
    ) -> None:
        """Show what ``craft`` can do to ``copied``, with ``omen`` ticked."""
        self.name.setText(craft.used.name)
        self.description.setText(craft.used.description)
        self._show_omens(craft.omens, omen)
        targets = targets_of(craft.used, copied) if is_mark(craft.used) else ()
        self._show_targets(targets)

        def update() -> None:
            ticked = [omen for omen, box in self.omens.items() if box.isChecked()]
            target = self.target.currentData()
            self._show_outcomes(outcomes_of(craft.used, copied, ticked, target))

        self._update = update
        update()

    def show_rolls(self, outcomes: Outcomes) -> None:
        """Show ``outcomes``, which are the mods that the item can still get."""
        self.name.setText(STILL_ROLLS)
        self.description.setText(SHARES)
        self._show_omens(())
        self._show_targets(())
        self._show_outcomes(outcomes)

    def _show_omens(
        self, omens: Sequence[game_data.Omen], ticked: str | None = None
    ) -> None:
        for box in self.omens.values():
            self._omens.removeWidget(box)
            box.hide()
            box.deleteLater()
        self.omens = {}
        for omen in omens:
            if omen.id not in EFFECTS:
                continue
            box = QCheckBox(omen.name)
            box.setToolTip(omen.description)
            box.setChecked(omen.id == ticked)
            box.clicked.connect(partial(self._omen_clicked, omen.id))
            self._omens.addWidget(box)
            self.omens[omen.id] = box

    def _show_targets(self, targets: Sequence[CopiedMod]) -> None:
        self.target.clear()
        for mod in targets:
            text = mod.text.replace("\n", ", ")
            self.target.addItem(f"{_kind(mod)}: {text}", mod)
        self.target.setVisible(bool(targets))

    def _omen_clicked(self, clicked: str) -> None:
        for omen, box in self.omens.items():
            if omen != clicked and exclude_each_other(omen, clicked):
                box.setChecked(False)
        self._update()

    def _show_outcomes(self, outcomes: Outcomes | None) -> None:
        """Show ``outcomes``, or that they aren't known."""
        if outcomes is not None:
            self.list.show_outcomes(outcomes)
        self.list.setVisible(outcomes is not None)
        notes = (ONLY_DESCRIBED,) if outcomes is None else outcomes.notes
        note = " ".join(notes)
        self.note.setText(note)
        self.note.setVisible(bool(note))


class CraftView(QWidget):
    """An item, and what can be used on it or what one of these can do to it."""

    def __init__(self) -> None:
        """Create the view, hidden until there is an item."""
        super().__init__()
        self.item = ItemView()
        self.rolls = QPushButton(STILL_ROLLS)
        self.crafts = CraftList()
        self.note = QLabel(NOTHING_WORKS)
        """Shown instead of an empty list."""
        theme.style_dim(self.note)
        self.outcomes = OutcomeView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.item)
        layout.addWidget(self.rolls)
        layout.addWidget(self.crafts, 1)
        layout.addWidget(self.note)
        layout.addWidget(self.outcomes, 1)
        self._copied: CopiedItem | None = None
        self._still_rolls: Outcomes | None = None
        self.rolls.clicked.connect(self._open_rolls)
        self.crafts.craft_clicked.connect(self._open)
        self.outcomes.back.clicked.connect(self._close)
        self.hide()

    def show_item(self, copied: CopiedItem, crafts: Crafts) -> None:
        """Show ``copied`` and the ``crafts`` that work on it."""
        self._copied = copied
        self.item.show_item(copied)
        self._still_rolls = still_rolls(copied)
        self.rolls.setVisible(self._still_rolls is not None)
        self.crafts.show_crafts(crafts)
        any_crafts = bool(crafts.currency or crafts.essences)
        self.crafts.setVisible(any_crafts)
        self.note.setVisible(not any_crafts)
        self.outcomes.hide()
        self.show()

    def _open(self, craft: Craft, omen: str | None) -> None:
        assert self._copied is not None  # Only its crafts can be clicked.
        self.outcomes.show_craft(craft, self._copied, omen)
        self._show_outcomes()

    def _open_rolls(self) -> None:
        assert self._still_rolls is not None  # The button is hidden otherwise.
        self.outcomes.show_rolls(self._still_rolls)
        self._show_outcomes()

    def _show_outcomes(self) -> None:
        self.rolls.hide()
        self.crafts.hide()
        self.note.hide()
        self.outcomes.show()

    def _close(self) -> None:
        self.outcomes.hide()
        self.rolls.setVisible(self._still_rolls is not None)
        has_crafts = self.crafts.topLevelItemCount() > 0
        self.crafts.setVisible(has_crafts)
        self.note.setVisible(not has_crafts)

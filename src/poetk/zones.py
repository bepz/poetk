"""The campaign's zones by act, to name zones and let the user choose one.

The game identifies zones by area id, such as ``G1_1`` for The Riverbank,
because names aren't unique. Use `bundled_zones` to look up a zone's name,
`ZonePicker` to let the user choose a zone by name, and `ZoneId` for options
that hold a zone: the options show a `ZonePicker` for them.

The list is shipped as ``zones.json`` next to this module.
"""

from collections import Counter
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Any, override

from pydantic import BaseModel, Field
from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from poetk import theme
from poetk.options import Editor, EditorContext, OptionEditor
from poetk.widgets import GroupedComboBox

ZONES_FILE_NAME = "zones.json"

LEVEL_ROLE = Qt.ItemDataRole.UserRole + 1
"""The item data of a `ZonePicker` that holds the zone's area level."""

TOWN_ICON = Path(__file__).with_name("icons") / "town.svg"
"""A house, which marks the towns, e.g. in a `ZonePicker`. Show it with
`theme.icon` to draw it in the theme's colors."""

_ZONE_ICON_SIZE = QSize(16, 16)
_LEVEL_MARGIN = 8


class Zone(BaseModel):
    """A zone of the campaign."""

    id: str
    name: str
    level: int = Field(ge=0, description="The area level: how strong its monsters are.")
    town: bool = Field(description="Whether it is a town, where an act starts.")
    waypoint: bool = Field(description="Whether it has a waypoint.")
    parent_town: str | None = Field(
        description="The id of the town the zone belongs to, if the game names one."
    )
    bosses: list[str] = Field(description="The names of its bosses, if any.")
    connections: list[str] = Field(
        description="The ids of the zones its exits lead to, in the game's order."
    )
    stage: int = Field(
        ge=1,
        description="When the zone opens within its group: 1, 2, … in campaign "
        "order. Zones of a stage open together, like a town and the zones "
        "around it.",
    )


class ZoneGroup(BaseModel):
    """The zones of an act, an interlude, or the endgame."""

    name: str
    zones: list[Zone] = Field(
        description="In campaign order: stage by stage, each along its paths."
    )


class ZoneList(BaseModel):
    """All campaign zones, grouped in campaign order."""

    source: str
    license: str
    groups: list[ZoneGroup] = Field(
        description="In campaign order: the acts, then the interludes, which "
        "can be played in any order, then the endgame."
    )

    def zone(self, zone_id: str) -> Zone | None:
        """The zone with ``zone_id``, or `None` if it is unknown."""
        return next(
            (
                zone
                for group in self.groups
                for zone in group.zones
                if zone.id == zone_id
            ),
            None,
        )

    def name(self, zone_id: str) -> str | None:
        """The name of the zone with ``zone_id``, or `None` if it is unknown."""
        zone = self.zone(zone_id)
        return None if zone is None else zone.name


@cache
def bundled_zones() -> ZoneList:
    """The zone list shipped with poetk."""
    text = files(__package__).joinpath(ZONES_FILE_NAME).read_text(encoding="utf-8")
    return ZoneList.model_validate_json(text)


class ZoneEditor(OptionEditor):
    """Lets the user choose a `ZoneId` option by the zone's name."""

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """A `ZonePicker`, with *None* first if the option is optional."""
        picker = ZonePicker(bundled_zones())
        if optional:
            picker.insertItem(0, _no_icon(), "None", "")
        picker.zone = current or ""

        def value() -> str | None:
            zone = picker.zone
            return None if optional and not zone else zone

        return Editor(picker, value)


ZoneId = Annotated[str, ZoneEditor()]
"""The area id of a zone, as an option the user chooses by the zone's name::

    class MyConfig(BaseModel):
        start_zone: ZoneId = "G1_1"
        finish_zone: ZoneId | None = None
"""


class ZonePicker(GroupedComboBox):
    """Chooses a zone by name, grouped by act. Typing jumps to a zone.

    The acts' names are headers: they group the zones, but can't be chosen.
    The list shows each zone's area level on the right, and marks towns with
    a house.
    """

    def __init__(self, zones: ZoneList) -> None:
        """List the zones of ``zones``, showing ids for names used twice."""
        super().__init__()
        self.setIconSize(_ZONE_ICON_SIZE)
        self.setItemDelegate(_LevelDelegate(self))
        town, other = theme.icon(TOWN_ICON), _no_icon()
        names = Counter(zone.name for group in zones.groups for zone in group.zones)
        for group in zones.groups:
            self.add_header(group.name)
            for zone in group.zones:
                text = (
                    zone.name if names[zone.name] == 1 else f"{zone.name} ({zone.id})"
                )
                self.addItem(town if zone.town else other, text, zone.id)
                self.setItemData(self.count() - 1, zone.level, LEVEL_ROLE)

    @property
    def zone(self) -> str:
        """The id of the chosen zone. A zone the list doesn't know is added."""
        return self.currentData()

    @zone.setter
    def zone(self, zone_id: str) -> None:
        if self.findData(zone_id) < 0:
            self.insertItem(0, _no_icon(), f"{zone_id} (unknown zone)", zone_id)
        self.setCurrentIndex(self.findData(zone_id))


def _no_icon() -> QIcon:
    """An empty icon, so that zones without one line up with the towns."""
    pixmap = QPixmap(_ZONE_ICON_SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    return QIcon(pixmap)


class _LevelDelegate(QStyledItemDelegate):
    """Draws a zone's area level right-aligned and dimmed, after its name."""

    @override
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        super().paint(painter, option, index)
        level = index.data(LEVEL_ROLE)
        if level is None:
            return
        painter.save()
        painter.setPen(QColor(theme.current().dim))
        area = option.rect.adjusted(0, 0, -_LEVEL_MARGIN, 0)
        alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        painter.drawText(area, alignment, str(level))
        painter.restore()

    @override
    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        """Leave room for the level after the name."""
        size = super().sizeHint(option, index)
        level = index.data(LEVEL_ROLE)
        if level is not None:
            size.setWidth(
                size.width()
                + option.fontMetrics.horizontalAdvance(f"  {level}")
                + _LEVEL_MARGIN
            )
        return size

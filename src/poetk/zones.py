"""The campaign's zones by act, to name zones and let the user choose one.

The game identifies zones by area id, such as ``G1_1`` for The Riverbank,
because names aren't unique. Use `bundled_zones` to look up a zone's name,
`ZonePicker` to let the user choose a zone by name, and `ZoneId` for options
that hold a zone: the options show a `ZonePicker` for them.

The list is generated from the poe2wiki by `poetk.update_zones` and shipped
as ``zones.json`` next to this module.
"""

from collections import Counter
from functools import cache
from importlib.resources import files
from typing import Annotated

from pydantic import BaseModel
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QComboBox

ZONES_FILE_NAME = "zones.json"


class Zone(BaseModel):
    """A zone of the campaign."""

    id: str
    name: str


class ZoneGroup(BaseModel):
    """The zones of an act, an interlude, or the endgame."""

    name: str
    zones: list[Zone]


class ZoneList(BaseModel):
    """All campaign zones, grouped in campaign order."""

    source: str
    license: str
    groups: list[ZoneGroup]

    def name(self, zone_id: str) -> str | None:
        """The name of the zone with ``zone_id``, or `None` if it is unknown."""
        return next(
            (
                zone.name
                for group in self.groups
                for zone in group.zones
                if zone.id == zone_id
            ),
            None,
        )


@cache
def bundled_zones() -> ZoneList:
    """The zone list shipped with poetk."""
    text = files(__package__).joinpath(ZONES_FILE_NAME).read_text(encoding="utf-8")
    return ZoneList.model_validate_json(text)


class ZoneIdMarker:
    """Marks `ZoneId` fields, so the options show a `ZonePicker` for them."""


ZoneId = Annotated[str, ZoneIdMarker()]
"""The area id of a zone, as an option the user chooses by the zone's name::

    class MyConfig(BaseModel):
        start_zone: ZoneId = "G1_1"
        finish_zone: ZoneId | None = None
"""


class ZonePicker(QComboBox):
    """Chooses a zone by name, grouped by act. Typing jumps to a zone."""

    def __init__(self, zones: ZoneList) -> None:
        """List the zones of ``zones``, showing ids for names used twice."""
        super().__init__()
        names = Counter(zone.name for group in zones.groups for zone in group.zones)
        for group in zones.groups:
            self._add_header(group.name)
            for zone in group.zones:
                text = (
                    zone.name if names[zone.name] == 1 else f"{zone.name} ({zone.id})"
                )
                self.addItem(f"  {text}", zone.id)

    def zone(self) -> str:
        """The id of the chosen zone."""
        return self.currentData()

    def set_zone(self, zone_id: str) -> None:
        """Choose ``zone_id``, adding it first if the zone list doesn't know it."""
        if self.findData(zone_id) < 0:
            self.insertItem(0, f"{zone_id} (unknown zone)", zone_id)
        self.setCurrentIndex(self.findData(zone_id))

    def _add_header(self, text: str) -> None:
        self.addItem(text)
        model = self.model()
        assert isinstance(model, QStandardItemModel)  # QComboBox's default model
        model.item(self.count() - 1).setEnabled(False)

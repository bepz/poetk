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
from typing import Annotated, Any

from pydantic import BaseModel, Field

from poetk.options import Editor, EditorContext, OptionEditor
from poetk.widgets import GroupedComboBox

ZONES_FILE_NAME = "zones.json"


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
    stage: int | None = Field(
        ge=0,
        description="When the zone opens within its group: 0 for the town, then "
        "1, 2, … in campaign order; zones of a stage open together. `None` "
        "if the game doesn't say, e.g. for zones reached by a quest event.",
    )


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


class ZoneEditor(OptionEditor):
    """Lets the user choose a `ZoneId` option by the zone's name."""

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """A `ZonePicker`, with *None* first if the option is optional."""
        picker = ZonePicker(bundled_zones())
        if optional:
            picker.insertItem(0, "None", "")
        picker.set_zone(current or "")

        def value() -> str | None:
            zone = picker.zone()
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
    """

    def __init__(self, zones: ZoneList) -> None:
        """List the zones of ``zones``, showing ids for names used twice."""
        super().__init__()
        names = Counter(zone.name for group in zones.groups for zone in group.zones)
        for group in zones.groups:
            self.add_header(group.name)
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

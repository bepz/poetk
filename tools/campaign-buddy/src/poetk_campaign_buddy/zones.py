"""The campaign's zones, by act, for zone names and the editor's zone picker.

The list is generated from the poe2wiki by `poetk_campaign_buddy.update_zones`
and shipped as ``zones.json`` next to this module.
"""

from functools import cache
from importlib.resources import files

from pydantic import BaseModel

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
    """The zone list shipped with the tool."""
    text = files(__package__).joinpath(ZONES_FILE_NAME).read_text(encoding="utf-8")
    return ZoneList.model_validate_json(text)

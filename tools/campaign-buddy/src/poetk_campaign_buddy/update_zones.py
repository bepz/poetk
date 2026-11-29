"""Regenerate ``zones.json`` from the poe2wiki's list of areas.

Run it after a game update adds or renames campaign zones::

    uv run python -m poetk_campaign_buddy.update_zones
"""

import html
import json
import re
import urllib.request
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from poetk_campaign_buddy.zones import ZONES_FILE_NAME, Zone, ZoneGroup, ZoneList

SOURCE = "https://www.poe2wiki.net/wiki/Path_of_Exile_2_Wiki"
LICENSE = "CC BY-NC-SA 3.0"

EXPORT_URL = (
    "https://www.poe2wiki.net/index.php?title=Special:CargoExport&tables=areas"
    "&fields=areas.id,areas.name,areas.area_level&limit=5000&format=json"
)

ENDGAME_TOWN = "G_Endgame_Town"

INTERLUDES: Mapping[int, str] = {
    1: "Interlude: The Curse of Holten",
    2: "Interlude: The Stolen Barya",
    3: "Interlude: Doryani's Contingency",
}
"""The interludes' names by the number in their area ids (``P1_…``)."""

_CAMPAIGN_ID = re.compile(r"(?:G(?P<act>\d+)|P(?P<interlude>\d+))_")


def _group_key(area_id: str) -> tuple[int, int] | None:
    """Where the area's group goes: acts, then interludes, then the endgame."""
    if area_id == ENDGAME_TOWN:
        return (2, 0)
    match = _CAMPAIGN_ID.match(area_id)
    if match is None:
        return None
    if match["act"]:
        return (0, int(match["act"]))
    return (1, int(match["interlude"]))


def _group_name(key: tuple[int, int]) -> str:
    kind, number = key
    if kind == 0:
        return f"Act {number}"
    if kind == 1:
        return INTERLUDES.get(number, f"Interlude {number}")
    return "Endgame"


def _by_town_then_level(entry: tuple[int, Zone]) -> tuple[bool, int, str]:
    # The town first: it is where each act starts and returns to.
    level, zone = entry
    return (not zone.id.lower().endswith("_town"), level, zone.id)


def _is_unused(area: Mapping[str, Any]) -> bool:
    return area["id"].endswith("_WorldMap") or area["name"].startswith("[DNT")


def group_zones(areas: Iterable[Mapping[str, Any]]) -> list[ZoneGroup]:
    """Pick the campaign zones from the wiki's ``areas`` and group them.

    Args:
        areas: Rows with ``id``, ``name`` and ``area level``, as the wiki's
            export returns them.

    Returns:
        Groups in campaign order, each starting with its town, then the
        zones by area level.
    """
    groups: dict[tuple[int, int], dict[str, tuple[int, Zone]]] = {}
    for area in areas:
        key = _group_key(area["id"])
        if key is None or _is_unused(area):
            continue
        name = html.unescape(area["name"]).strip()
        zone = Zone(id=area["id"], name=name)
        groups.setdefault(key, {})[zone.id] = (area["area level"], zone)
    return [
        ZoneGroup(
            name=_group_name(key),
            zones=[zone for _, zone in sorted(zones.values(), key=_by_town_then_level)],
        )
        for key, zones in sorted(groups.items())
    ]


def _download() -> list[dict[str, Any]]:  # pragma: no cover - needs the network
    request = urllib.request.Request(
        EXPORT_URL, headers={"User-Agent": "poetk-campaign-buddy"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main() -> None:  # pragma: no cover - downloads and overwrites the bundled file
    """Download the areas and write the bundled ``zones.json``."""
    zones = ZoneList(source=SOURCE, license=LICENSE, groups=group_zones(_download()))
    path = Path(__file__).with_name(ZONES_FILE_NAME)
    path.write_text(zones.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {sum(len(g.zones) for g in zones.groups)} zones to {path}.")


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()

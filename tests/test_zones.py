from PySide6.QtCore import Qt

from poetk.zones import Zone, ZoneGroup, ZoneList, ZonePicker, bundled_zones


def zone(zone_id: str, name: str, level: int) -> Zone:
    """A zone with only what the tests look at."""
    return Zone(
        id=zone_id,
        name=name,
        level=level,
        town=False,
        waypoint=True,
        parent_town=None,
        bosses=[],
        connections=[],
        stage=1,
    )


ZONES = ZoneList(
    source="test",
    license="test",
    groups=[
        ZoneGroup(name="Act 1", zones=[zone("G1_1", "The Riverbank", 1)]),
        ZoneGroup(name="Act 2", zones=[zone("G2_3a", "The Halani Gates", 21)]),
        ZoneGroup(
            name="Act 4",
            zones=[
                zone("G4_8a", "Arastas", 40),
                zone("G4_8b", "Arastas", 41),
            ],
        ),
    ],
)


def test_name_looks_up_zones_in_every_group() -> None:
    assert ZONES.name("G1_1") == "The Riverbank"
    assert ZONES.name("G2_3a") == "The Halani Gates"


def test_name_of_unknown_zone_is_none() -> None:
    assert ZONES.name("G9_1") is None


def test_bundled_zones_start_with_act_1_and_credit_the_source() -> None:
    zones = bundled_zones()

    assert zones.groups[0].name == "Act 1"
    assert zones.name("G1_1") == "The Riverbank"
    town, riverbank = zones.groups[0].zones[:2]
    assert (town.id, town.town, town.stage) == ("G1_town", True, 0)
    assert riverbank.level == 1
    assert riverbank.bosses == ["The Bloated Miller"]
    assert riverbank.connections == ["G1_town"]
    assert (riverbank.waypoint, riverbank.stage) == (False, 1)
    assert zones.source == "Path of Exile 2"
    assert "Grinding Gear Games" in zones.license


def test_picker_groups_zones_and_tells_apart_names_used_twice(qapp: object) -> None:
    picker = ZonePicker(ZONES)

    assert [picker.itemText(row) for row in range(picker.count())] == [
        "Act 1",
        "  The Riverbank",
        "Act 2",
        "  The Halani Gates",
        "Act 4",
        "  Arastas (G4_8a)",
        "  Arastas (G4_8b)",
    ]
    assert not picker.model().index(0, 0).flags() & Qt.ItemFlag.ItemIsEnabled


def test_picker_keeps_unknown_zones(qapp: object) -> None:
    picker = ZonePicker(ZONES)

    picker.set_zone("G9_1")

    assert picker.currentText() == "G9_1 (unknown zone)"
    assert picker.zone() == "G9_1"

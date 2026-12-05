from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QListView
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.zones import (
    LEVEL_ROLE,
    Zone,
    ZoneGroup,
    ZoneList,
    ZonePicker,
    bundled_zones,
)


def zone(zone_id: str, name: str, level: int, *, town: bool = False) -> Zone:
    """A zone with only what the tests look at."""
    return Zone(
        id=zone_id,
        name=name,
        level=level,
        town=town,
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
        ZoneGroup(
            name="Act 1",
            zones=[
                zone("G1_town", "Clearfell Encampment", 15, town=True),
                zone("G1_1", "The Riverbank", 1),
            ],
        ),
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


def test_zone_looks_up_all_about_a_zone() -> None:
    town = ZONES.zone("G1_town")

    assert town is not None
    assert (town.name, town.town) == ("Clearfell Encampment", True)
    assert ZONES.zone("G9_1") is None


def test_bundled_zones_start_with_act_1_and_credit_the_source() -> None:
    zones = bundled_zones()

    assert zones.groups[0].name == "Act 1"
    assert zones.name("G1_1") == "The Riverbank"
    riverbank, town = zones.groups[0].zones[:2]  # In campaign order.
    assert (riverbank.id, riverbank.level, riverbank.stage) == ("G1_1", 1, 1)
    assert riverbank.bosses == ["The Bloated Miller"]
    assert riverbank.connections == ["G1_town"]
    assert not riverbank.waypoint
    assert (town.id, town.town, town.stage) == ("G1_town", True, 2)
    assert zones.source == "Path of Exile 2"
    assert "Grinding Gear Games" in zones.license


def test_picker_groups_zones_and_tells_apart_names_used_twice(qapp: object) -> None:
    picker = ZonePicker(ZONES)

    assert [picker.itemText(row) for row in range(picker.count())] == [
        "Act 1",
        "Clearfell Encampment",
        "The Riverbank",
        "Act 2",
        "The Halani Gates",
        "Act 4",
        "Arastas (G4_8a)",
        "Arastas (G4_8b)",
    ]
    assert not picker.model().index(0, 0).flags() & Qt.ItemFlag.ItemIsEnabled


def test_picker_knows_each_zones_level(qapp: object) -> None:
    picker = ZonePicker(ZONES)

    levels = [picker.itemData(row, LEVEL_ROLE) for row in range(picker.count())]

    assert levels == [None, 15, 1, None, 21, None, 40, 41]


def test_picker_marks_towns(qapp: object) -> None:
    picker = ZonePicker(ZONES)
    town, riverbank = picker.itemIcon(1), picker.itemIcon(2)

    assert not town.isNull()
    assert town.cacheKey() != riverbank.cacheKey()


def is_dim(color: QColor) -> bool:
    expected = QColor(theme.current().dim)
    return all(
        abs(a - b) < 60
        for a, b in [
            (color.red(), expected.red()),
            (color.green(), expected.green()),
            (color.blue(), expected.blue()),
        ]
    )


def dim_pixels(image: QImage, area: QRect) -> int:
    return sum(
        is_dim(image.pixelColor(x, y))
        for x in range(area.left(), area.right())
        for y in range(area.top(), area.bottom())
    )


def test_picker_shows_levels_at_the_right_of_zones(qapp: object, qtbot: QtBot) -> None:
    picker = ZonePicker(ZONES)
    view = QListView()
    qtbot.addWidget(view)
    view.setModel(picker.model())
    view.setItemDelegate(picker.itemDelegate())
    view.setStyleSheet("background: black; color: white;")
    view.resize(500, 300)

    image = view.viewport().grab().toImage()

    def right_end(row: int) -> QRect:
        rect = view.visualRect(picker.model().index(row, 0))
        return QRect(rect.right() - 40, rect.top(), 40, rect.height())

    assert dim_pixels(image, right_end(2)) > 0  # The Riverbank's level.
    assert dim_pixels(image, right_end(0)) == 0  # The header has none.


def test_picker_keeps_unknown_zones(qapp: object) -> None:
    picker = ZonePicker(ZONES)

    picker.zone = "G9_1"

    assert picker.currentText() == "G9_1 (unknown zone)"
    assert picker.zone == "G9_1"

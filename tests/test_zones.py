import pytest
from PySide6.QtCore import QModelIndex, Qt
from pytestqt.qtbot import QtBot

from poetk.zones import Zone, ZoneGroup, ZoneList, ZonePicker, bundled_zones

ZONES = ZoneList(
    source="test",
    license="test",
    groups=[
        ZoneGroup(name="Act 1", zones=[Zone(id="G1_1", name="The Riverbank")]),
        ZoneGroup(name="Act 2", zones=[Zone(id="G2_3a", name="The Halani Gates")]),
        ZoneGroup(
            name="Act 4",
            zones=[Zone(id="G4_8a", name="Arastas"), Zone(id="G4_8b", name="Arastas")],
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
    assert "poe2wiki" in zones.source
    assert zones.license == "CC BY-NC-SA 3.0"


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


class TestPickerGroupHeaders:
    @pytest.fixture
    def picker(self, qtbot: QtBot) -> ZonePicker:
        picker = ZonePicker(ZONES)
        qtbot.addWidget(picker)
        picker.set_zone("G2_3a")
        picker.show()
        picker.showPopup()
        return picker

    def header(self, picker: ZonePicker, text: str) -> QModelIndex:
        return picker.model().index(picker.findText(text), 0)

    def test_headers_cant_be_selected(self, picker: ZonePicker) -> None:
        flags = self.header(picker, "Act 1").flags()

        assert not flags & Qt.ItemFlag.ItemIsEnabled
        assert not flags & Qt.ItemFlag.ItemIsSelectable

    def test_clicking_a_header_keeps_the_list_open(
        self, picker: ZonePicker, qtbot: QtBot
    ) -> None:
        view = picker.view()
        header = view.visualRect(self.header(picker, "Act 1")).center()

        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=header)

        assert view.isVisible()
        assert picker.zone() == "G2_3a"

    def test_clicking_a_zone_chooses_it(self, picker: ZonePicker, qtbot: QtBot) -> None:
        view = picker.view()
        zone = view.visualRect(self.header(picker, "  The Riverbank")).center()

        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=zone)

        assert not view.isVisible()
        assert picker.zone() == "G1_1"

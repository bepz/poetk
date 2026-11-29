from poetk_campaign_buddy.zones import Zone, ZoneGroup, ZoneList, bundled_zones

ZONES = ZoneList(
    source="test",
    license="test",
    groups=[
        ZoneGroup(name="Act 1", zones=[Zone(id="G1_1", name="The Riverbank")]),
        ZoneGroup(name="Act 2", zones=[Zone(id="G2_3a", name="The Halani Gates")]),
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

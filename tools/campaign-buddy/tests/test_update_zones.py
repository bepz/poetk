from typing import Any

from poetk_campaign_buddy.update_zones import group_zones
from poetk_campaign_buddy.zones import Zone


def area(area_id: str, name: str, level: int = 1) -> dict[str, Any]:
    """A row as the wiki's export returns it."""
    return {"id": area_id, "name": name, "area level": level}


def test_groups_acts_then_interludes_then_endgame() -> None:
    groups = group_zones(
        [
            area("G_Endgame_Town", "The Ziggurat Refuge"),
            area("P2_1", "The Khari Crossing"),
            area("G10_1", "Far Away"),
            area("P1_1", "Scorched Farmlands"),
            area("G2_1", "Vastiri Outskirts"),
            area("G1_1", "The Riverbank"),
            area("P7_1", "Not Yet Released"),
        ]
    )

    assert [group.name for group in groups] == [
        "Act 1",
        "Act 2",
        "Act 10",
        "Interlude: The Curse of Holten",
        "Interlude: The Stolen Barya",
        "Interlude 7",
        "Endgame",
    ]


def test_skips_areas_outside_the_campaign_and_unused_ones() -> None:
    groups = group_zones(
        [
            area("G1_1", "The Riverbank"),
            area("G1_WorldMap", "Act 1"),
            area("G4_12", "[DNT-UNUSED] Precursor Forge"),
            area("MapDecay", "Decay"),
            area("HideoutFelled", "Felled Hideout"),
        ]
    )

    assert [zone.id for group in groups for zone in group.zones] == ["G1_1"]


def test_orders_zones_town_first_then_by_level() -> None:
    (group,) = group_zones(
        [
            area("G1_4", "The Grelwood", level=4),
            area("G1_town", "Clearfell Encampment", level=15),
            area("G1_2", "Clearfell", level=2),
        ]
    )

    assert [zone.id for zone in group.zones] == ["G1_town", "G1_2", "G1_4"]


def test_decodes_names_and_keeps_each_id_once() -> None:
    (group,) = group_zones(
        [
            area("G2_2", "Traitor&#039;s Passage "),
            area("G2_2", "Traitor&#039;s Passage "),
        ]
    )

    assert group.zones == [Zone(id="G2_2", name="Traitor's Passage")]

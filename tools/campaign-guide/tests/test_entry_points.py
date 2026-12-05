from importlib.metadata import entry_points

from poetk_campaign_guide.companion import CampaignGuide


def test_companion_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="campaign-guide")

    assert entry_point.load() is CampaignGuide

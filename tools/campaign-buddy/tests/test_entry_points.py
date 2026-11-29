from importlib.metadata import entry_points

from poetk_campaign_buddy.companion import CampaignBuddy
from poetk_campaign_buddy.editor import CampaignBuddyEditor


def test_companion_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="campaign-buddy")

    assert entry_point.load() is CampaignBuddy


def test_editor_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="campaign-buddy-editor")

    assert entry_point.load() is CampaignBuddyEditor

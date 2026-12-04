from importlib.metadata import entry_points

from poetk_session_stats import SessionStatsTool


def test_session_stats_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="session-stats")

    assert entry_point.load() is SessionStatsTool

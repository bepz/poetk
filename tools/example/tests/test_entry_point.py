from importlib.metadata import entry_points

from poetk_example import SessionStatsTool


def test_example_tool_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="example")

    assert entry_point.load() is SessionStatsTool

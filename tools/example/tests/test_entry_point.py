from importlib.metadata import entry_points

import poetk_example


def test_example_tool_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="example")

    assert entry_point.load() is poetk_example

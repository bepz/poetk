import pytest

from poetk.actions import Action, Actions


def action(action_id: str) -> Action:
    return Action(action_id, tool="Sample", title="Reset", run=lambda: None)


def test_lists_actions_until_they_are_removed() -> None:
    actions = Actions()
    first, second = action("first"), action("second")
    remove_first = actions.add(first)
    actions.add(second)
    assert actions.all == [first, second]

    remove_first()

    assert actions.all == [second]


def test_tells_when_actions_change() -> None:
    actions = Actions()
    counts: list[int] = []
    remove_handler = actions.on_changed(lambda: counts.append(len(actions.all)))

    actions.add(action("first"))()
    remove_handler()
    actions.add(action("second"))

    assert counts == [1, 0]


def test_ids_are_unique() -> None:
    actions = Actions()
    actions.add(action("first"))

    with pytest.raises(ValueError, match="'first'"):
        actions.add(action("first"))

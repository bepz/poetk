from pytestqt.qtbot import QtBot

from poetk._handlers import Handlers


def fail(value: int) -> None:
    raise RuntimeError(f"failed on {value}")


def test_calls_the_handlers_in_the_order_they_were_added() -> None:
    handlers = Handlers[int]()
    calls: list[str] = []
    handlers.add(lambda value: calls.append(f"first {value}"))
    handlers.add(lambda value: calls.append(f"second {value}"))

    handlers.call(1)

    assert calls == ["first 1", "second 1"]


def test_removed_handler_is_not_called() -> None:
    handlers = Handlers[int]()
    calls: list[int] = []
    remove = handlers.add(calls.append)

    remove()
    handlers.call(1)

    assert calls == []


def test_failing_handler_does_not_stop_the_others(qtbot: QtBot) -> None:
    handlers = Handlers[int]()
    calls: list[int] = []
    handlers.add(fail)
    handlers.add(calls.append)

    with qtbot.capture_exceptions() as errors:
        handlers.call(1)

    assert calls == [1]
    assert [str(error) for _kind, error, _traceback in errors] == ["failed on 1"]

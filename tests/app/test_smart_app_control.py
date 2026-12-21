import sys

import pytest

from poetk.app import smart_app_control

read_state = smart_app_control._read_state
"""The real one: the tests' fixture replaces it."""


@pytest.mark.parametrize(
    ("state", "on"),
    [(0, False), (1, True), (2, False), (None, False)],
    ids=["off", "on", "evaluating", "no smart app control"],
)
def test_is_on_only_while_it_blocks(
    smart_app_control_state: list[int | None], state: int | None, on: bool
) -> None:
    smart_app_control_state[0] = state

    assert smart_app_control.is_on() is on


@pytest.mark.parametrize(
    ("message", "blocked"),
    [
        (
            "Win32 error: An Application Control policy has blocked this file. "
            "(0x800711C7)",
            True,
        ),
        ("Win32 error: This program is blocked by group policy. (0x800704EC)", True),
        ("IO error: Zugriff verweigert (os error 4551)", True),
        ("IO error: The system cannot find the file specified. (os error 2)", False),
        ("Network error: timed out", False),
    ],
)
def test_knows_when_windows_didnt_let_a_program_start(
    message: str, blocked: bool
) -> None:
    assert smart_app_control.blocked_start(RuntimeError(message)) is blocked


def test_other_systems_have_no_smart_app_control(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert read_state() is None

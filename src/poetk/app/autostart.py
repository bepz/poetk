"""Starts poetk when the user signs in to Windows."""

import sys
from typing import Protocol

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
"""The user's programs that Windows starts when they sign in."""

VALUE_NAME = "poetk"

CANT_START_WITH_WINDOWS = "Only installed or portable poetk starts with Windows."
"""Shown in the options of poetk run from source."""


class _Backend(Protocol):
    def read(self) -> str | None:
        """The command Windows runs for poetk on sign-in, if any."""

    def write(self, command: str) -> None:
        """Have Windows run ``command`` on sign-in."""

    def delete(self) -> None:
        """Have Windows run nothing for poetk on sign-in."""


class Autostart:
    """Whether Windows starts this poetk when the user signs in.

    Only a built poetk, installed or portable, can start with Windows: run
    from source, there's no program to start.
    """

    def __init__(self) -> None:
        """Connect to Windows' list of programs to start on sign-in."""
        self._backend = _create_backend()

    @property
    def available(self) -> bool:
        """Whether this poetk can start with Windows."""
        return self._usable_backend() is not None

    @property
    def enabled(self) -> bool:
        """Whether Windows starts this poetk on sign-in.

        Setting it to `True` also points Windows to this poetk again, e.g. a
        portable one the user moved. Does nothing where it isn't `available`.
        """
        backend = self._usable_backend()
        return backend is not None and backend.read() == _command()

    @enabled.setter
    def enabled(self, enabled: bool) -> None:
        backend = self._usable_backend()
        if backend is None:
            return
        if enabled:
            backend.write(_command())
        elif backend.read() is not None:
            backend.delete()

    def _usable_backend(self) -> _Backend | None:
        return self._backend if getattr(sys, "frozen", False) else None


def stop_starting_with_windows(*_: object) -> None:
    """Have Windows no longer start poetk, e.g. before it's uninstalled.

    Takes and ignores what the uninstaller passes.
    """
    Autostart().enabled = False


def _command() -> str:
    return f'"{sys.executable}"'


def _create_backend() -> _Backend | None:
    if sys.platform == "win32":
        return _RegistryBackend()  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - testing needs the real registry
    import winreg

    class _RegistryBackend:
        """The user's ``Run`` key in the registry."""

        def read(self) -> str | None:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                    command, _ = winreg.QueryValueEx(key, VALUE_NAME)
            except FileNotFoundError:
                return None
            return command

        def write(self, command: str) -> None:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command)

        def delete(self) -> None:
            access = winreg.KEY_SET_VALUE
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, access) as key:
                winreg.DeleteValue(key, VALUE_NAME)

"""Windows' Smart App Control, which blocks programs that Windows doesn't trust.

poetk isn't signed, so Smart App Control can block its updates: Velopack's
installer, or the new poetk once it is installed.
"""

import re
import sys

POLICY_KEY = r"SYSTEM\CurrentControlSet\Control\CI\Policy"
"""Under ``HKEY_LOCAL_MACHINE``."""

STATE_VALUE = "VerifiedAndReputablePolicyState"
"""0 while Smart App Control is off, 1 while it blocks, and 2 while it only
watches which programs run, to decide whether to turn itself on."""

_ON = 1

_BLOCKED = re.compile(r"0x800711C7|0x800704EC|os error (?:4551|1260)\b", re.IGNORECASE)
"""Windows' errors for a program that a policy doesn't let start, as Velopack
words them: ``ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION`` and
``ERROR_ACCESS_DISABLED_BY_POLICY``, as an HRESULT or Win32 error code."""


def is_on() -> bool:
    """Whether Smart App Control blocks programs that Windows doesn't trust."""
    return _read_state() == _ON


def blocked_start(error: Exception) -> bool:
    """Whether ``error`` says that Windows didn't let a program start.

    That's what Smart App Control does to a program it doesn't trust.
    """
    return _BLOCKED.search(str(error)) is not None


def _read_state() -> int | None:
    if sys.platform == "win32":
        return _registry_state()  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - testing needs the real registry
    import winreg

    def _registry_state() -> int | None:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, POLICY_KEY) as key:
                state, _ = winreg.QueryValueEx(key, STATE_VALUE)
        except OSError:
            return None  # Windows 10 has no Smart App Control.
        return state if isinstance(state, int) else None

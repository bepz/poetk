"""Keeps poetk from running twice.

A second poetk would show a second overlay with every tool twice, and
couldn't register the hotkeys, which the first one already has.
"""

from pathlib import Path

from PySide6.QtCore import QLockFile

LOCK_FILE_NAME = "poetk.lock"
"""Stored next to the configuration file while poetk runs."""

ALREADY_RUNNING = (
    "poetk is already running. Find its icon in the system tray, next to the "
    "clock: Windows may hide it behind the arrow there."
)


def claim(lock_path: Path) -> QLockFile | None:
    """Claim to be the only poetk that runs, until the returned lock is gone.

    Returns:
        The lock, which poetk keeps while it runs, or `None` if another poetk
        has it. A lock that a crashed poetk left behind doesn't count.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(lock_path))
    # poetk keeps its lock as long as it runs. Qt recognizes the lock of a
    # crashed poetk by its process, which is gone, rather than by its age.
    lock.setStaleLockTime(0)
    return lock if lock.tryLock(0) else None

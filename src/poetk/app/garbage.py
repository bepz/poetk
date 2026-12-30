"""Collecting garbage in the main thread only, as Qt's objects need it.

Python frees most objects as soon as nothing uses them. Objects that refer to
each other wait for its garbage collector, which runs in whichever thread
happens to create the next object, like the one that looks for updates. But Qt
only allows to delete its timers and widgets in the thread they belong to: when
another thread deletes a running timer, poetk crashes once it is due.
"""

import gc

from PySide6.QtCore import QObject, QTimer

INTERVAL_MS = 30_000
"""How often garbage is collected at most. It takes about 20 ms."""


def collect_in_main_thread(parent: QObject) -> QTimer:
    """Collect garbage in this thread from now on, and never in another.

    Call it in the main thread. Garbage is collected until ``parent`` is deleted.

    Returns:
        The timer that collects it.
    """
    gc.disable()
    timer = QTimer(parent)
    timer.timeout.connect(_collect_if_due)
    timer.start(INTERVAL_MS)
    return timer


def _collect_if_due() -> None:
    """Collect garbage if Python would have, by the number of new objects."""
    if gc.get_count()[0] > gc.get_threshold()[0]:
        gc.collect()

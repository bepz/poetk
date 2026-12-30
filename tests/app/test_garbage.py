import gc
import threading
import weakref
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QObject

from poetk.app.garbage import collect_in_main_thread


@pytest.fixture
def automatic_collection() -> Iterator[None]:
    """Let Python collect garbage in any thread, as it does by default."""
    gc.enable()
    yield
    gc.disable()


class Leftover(QObject):
    """A Qt object that only the garbage collector frees, as it refers to itself."""

    def __init__(self) -> None:
        super().__init__()
        self.itself = self


def create_objects_in_a_thread() -> list[object]:
    """Create enough objects for Python to collect garbage, and return them."""
    objects: list[object] = []
    count = 100 * gc.get_threshold()[0]
    thread = threading.Thread(target=lambda: objects.extend([] for _ in range(count)))
    thread.start()
    thread.join()
    return objects


@pytest.mark.usefixtures("automatic_collection")
def test_qt_objects_are_only_deleted_in_the_main_thread(qapp: QObject) -> None:
    parent = QObject()
    timer = collect_in_main_thread(parent)
    leftover = weakref.ref(Leftover())

    objects = create_objects_in_a_thread()
    assert leftover() is not None

    timer.timeout.emit()
    assert leftover() is None
    assert objects  # Freed objects wouldn't count as new ones.


def test_garbage_isnt_collected_without_new_objects(qapp: QObject) -> None:
    parent = QObject()
    timer = collect_in_main_thread(parent)
    gc.collect()
    leftover = weakref.ref(Leftover())

    timer.timeout.emit()

    assert leftover() is not None

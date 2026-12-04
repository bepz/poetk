import subprocess
import sys
from pathlib import Path

from poetk.app.single_instance import claim

CRASH = """
import os, sys
from pathlib import Path
from poetk.app.single_instance import claim

lock = claim(Path(sys.argv[1]))
assert lock is not None
os._exit(1)  # Like a crash: nothing cleans up, so the lock file stays.
"""


def test_only_one_poetk_has_the_lock(tmp_path: Path) -> None:
    lock_path = tmp_path / "poetk" / "poetk.lock"
    first = claim(lock_path)

    assert first is not None
    assert claim(lock_path) is None


def test_the_lock_is_free_again_once_poetk_quits(tmp_path: Path) -> None:
    lock_path = tmp_path / "poetk.lock"
    first = claim(lock_path)
    assert first is not None

    first.unlock()

    assert claim(lock_path) is not None


def test_a_crashed_poetk_doesnt_keep_the_lock(tmp_path: Path) -> None:
    lock_path = tmp_path / "poetk.lock"
    subprocess.run([sys.executable, "-c", CRASH, str(lock_path)], check=False)
    assert lock_path.exists()

    assert claim(lock_path) is not None

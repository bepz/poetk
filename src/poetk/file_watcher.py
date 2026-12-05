"""Following changes of files and folders, also those made outside poetk."""

from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher


class FileWatcher:
    """Calls a handler when one of its `paths` changes.

    Get one from `ToolContext.add_file_watcher`. It stops when the tool
    stops.
    """

    def __init__(self, handler: Callable[[], None]) -> None:
        """Call ``handler`` on changes, once `paths` are set.

        Use `ToolContext.add_file_watcher` instead, which stops the watcher
        when the tool stops.
        """
        self._handler = handler
        self._paths: list[Path] = []
        self._watcher = QFileSystemWatcher()
        self._watcher.fileChanged.connect(self._changed)
        self._watcher.directoryChanged.connect(self._changed)

    @property
    def paths(self) -> Sequence[Path]:
        """The files and folders watched; set it to watch others.

        A folder changes when a file in it is added, renamed or deleted. A
        file's folder is watched as well, because editors often save a file
        by replacing it, which would end watching the file. So changes of the
        other files in the folder call the handler too. A file that doesn't
        exist yet is watched once it appears.
        """
        return list(self._paths)

    @paths.setter
    def paths(self, paths: Iterable[Path]) -> None:
        self._paths = list(paths)
        self._watch()

    def _watch(self) -> None:
        watched = self._watcher.files() + self._watcher.directories()
        if watched:
            self._watcher.removePaths(watched)
        wanted = dict.fromkeys(
            str(watched_path)
            for path in self._paths
            for watched_path in ([path] if path.is_dir() else [path, path.parent])
            if watched_path.exists()
        )
        if wanted:
            self._watcher.addPaths(list(wanted))

    def _changed(self) -> None:
        self._watch()  # A replaced or new file needs watching again.
        self._handler()

    def _delete(self) -> None:
        """Stop for good. `ToolContext` does this when the tool stops."""
        self._watcher.blockSignals(True)
        self._watcher.deleteLater()

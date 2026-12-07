import pathlib
from typing import Callable

from eval.ui import app_core


class FolderChangeMonitor(app_core.Timer):
    """On a tick, calls on_changed if what is under the folder is not as on the tick before."""

    def __init__(self, folder: pathlib.Path, on_changed: Callable[[], None]) -> None:
        self._folder = folder
        self._on_changed = on_changed
        self._seen: dict[pathlib.Path, tuple[int, int]] = {}

    def tick(self) -> None:
        found = {}
        for path in self._folder.rglob("*"):
            try:
                path_stat = path.stat()
            except FileNotFoundError:
                # It was removed after it was listed.
                continue
            # What was written to has another size or another time of its last change.
            found[path] = (path_stat.st_size, path_stat.st_mtime_ns)
        if found != self._seen:
            self._seen = found
            self._on_changed()

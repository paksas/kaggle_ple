import contextlib
import io
from typing import Generator


class Project:

    def __init__(self) -> None:
        self._tasks: list[str] = []
        self._files: list[bytes] = []
        self._scratchpad: str = ""

    def append_note(self, note: str) -> None:
        self._scratchpad += note

    @property
    def scratchpad(self) -> str:
        return self._scratchpad

    def add_task(self, task: str) -> None:
        self._tasks.append(task)

    def del_task(self, index: int) -> None:
        self._tasks.pop(index)

    @property
    def tasks(self) -> list[str]:
        return self._tasks

    @contextlib.contextmanager
    def add_file(self) -> Generator[io.BytesIO, None, None]:
        stream = io.BytesIO()
        yield stream
        content = stream.getvalue()
        self._files.append(content)

    def del_file(self, index: int) -> None:
        self._tasks.pop(index)

    @property
    def files(self) -> list[bytes]:
        return self._files
    
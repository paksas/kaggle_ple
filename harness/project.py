import contextlib
import io
from typing import Generator


class Project:

    def __init__(self) -> None:
        self._tasks: list[str] = []
        self._files: list[bytes] = []
        self._scratchpad: str = ""

    def append_note(self, note: str) -> None:
        """Add a note to the end of the project's scratchpad.

        Args:
            note: the text to add
        """
        self._scratchpad += note

    def scratchpad(self) -> str:
        """Read the project's scratchpad: the notes added so far, in the order they were added."""
        return self._scratchpad

    def add_task(self, task: str) -> None:
        """Add a task to the end of the project's task list.

        Args:
            task: what has to be done
        """
        self._tasks.append(task)

    def del_task(self, index: int) -> None:
        """Remove a task from the project's task list.

        Args:
            index: the task's position in the list, counting from 0
        """
        self._tasks.pop(index)

    @property
    def tasks(self) -> list[str]:
        """The project's task list, in the order the tasks were added."""
        return self._tasks

    @contextlib.contextmanager
    def add_file(self) -> Generator[io.BytesIO, None, None]:
        """Open a new file for writing.

        Yields a stream to write the file's bytes into. The file joins the project's
        files when the `with` block ends, and is dropped if the block raises.
        """
        stream = io.BytesIO()
        yield stream
        content = stream.getvalue()
        self._files.append(content)

    def del_file(self, index: int) -> None:
        """Remove a file from the project's files.

        Args:
            index: the file's position in the list, counting from 0
        """
        self._files.pop(index)

    @property
    def files(self) -> list[bytes]:
        """The project's files, in the order they were added."""
        return self._files
    
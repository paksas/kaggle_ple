from typing import Callable

from textual import app
from textual import containers

from eval.ui.components import dropdown


OnTaskSelectedCb = Callable[[str], None]


class SessionUI(containers.Vertical):
    """The dev tasks to pick one from; hidden until it is shown."""

    DEFAULT_CSS = """
    SessionUI { height: auto; }
    """

    def __init__(self) -> None:
        super().__init__()
        self._tasks: list[str] = []
        self._on_task_selected_cb: OnTaskSelectedCb | None = None
        self.show(False)

    def set_tasks(self, tasks: list[str]) -> None:
        """The tasks to pick from; they are taken when the ui is put on the screen."""
        self._tasks = tasks

    def set_on_task_selected(self, callback: OnTaskSelectedCb) -> None:
        self._on_task_selected_cb = callback

    def show(self, visible: bool) -> None:
        self.display = visible
        # What is not displayed does not take the keys either.
        self.disabled = not visible

    def compose(self) -> app.ComposeResult:
        tasks = dropdown.Dropdown(
            self._tasks, placeholder="which dev task to run?", on_select=self._select_task
        )
        yield tasks

    def _select_task(self, task: str) -> None:
        if self._on_task_selected_cb is not None:
            self._on_task_selected_cb(task)
        # The keys go to what follows the dropdown from here on.
        self.screen.focus_next()

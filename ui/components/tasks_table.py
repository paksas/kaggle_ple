from typing import Callable

from rich import text
from textual import widgets

from harness import logger
from harness import project
from ui.components.logs_view import state


OnTaskSelectedCb = Callable[[project.Task], None]


class TasksTable(widgets.DataTable):
    """The open tasks of a project, who each is for and which is worked on now; the task the cursor
    is moved to is selected."""

    DEFAULT_CSS = """
    TasksTable { height: 25%; border: round $primary; border-title-color: $text; }
    """

    def __init__(self) -> None:
        super().__init__(cursor_type="row")
        self.border_title = "open tasks"
        self._on_task_selected_cb: OnTaskSelectedCb | None = None
        self._tasks: dict[str, project.Task] = {}
        # What the logs call the tasks that agents work on now.
        self._worked_on: list[str] = []

    def on_mount(self) -> None:
        self.add_column("assignee", key="assignee")
        self.add_column("status", key="status", width=7)
        self.add_column("task", key="task")

    def set_on_task_selected(self, callback: OnTaskSelectedCb) -> None:
        """The callback is given each task selected."""
        self._on_task_selected_cb = callback

    def set_tasks(self, tasks: list[project.Task]) -> None:
        """Adds a row for each task that has none, and removes the rows of the tasks that are gone."""
        task_count = len(tasks)
        self.border_title = f"open tasks: {task_count}"
        tasks_by_id = {task.id: task for task in tasks}

        gone_task_ids = [task_id for task_id in self._tasks if task_id not in tasks_by_id]
        for task_id in gone_task_ids:
            self.remove_row(task_id)
        for task in tasks:
            if task.id not in self._tasks:
                # A row has one line; all of the description is shown once the task is selected.
                first_line, _, _ = task.description.partition("\n")
                description = text.Text(first_line)
                description.truncate(80, overflow="ellipsis")
                self.add_row(task.assignee, "", description, key=task.id)
        self._tasks = tasks_by_id
        self._show_statuses()

    def set_agents(self, agents: list[state.AgentLog]) -> None:
        """Marks the tasks the agents are working on."""
        task_logs = [task_log for agent in agents for task_log in agent.task_logs]
        self._worked_on = [task_log.task_id for task_log in task_logs if task_log.working]
        self._show_statuses()

    def _show_statuses(self) -> None:
        for task_id in self._tasks:
            # The logs know a task by the folder the logger keeps its logs in.
            task_folder = logger.task_dir(task_id)
            status = text.Text("")
            if task_folder.name in self._worked_on:
                status = text.Text("working", style="green")
            self.update_cell(task_id, "status", status)

    def on_data_table_row_highlighted(self) -> None:
        # The cursor moves by itself too, when its task is gone; only a move with the keys selects.
        if self.has_focus:
            self._select_task_under_cursor()

    def on_focus(self) -> None:
        self._select_task_under_cursor()

    def _select_task_under_cursor(self) -> None:
        if self.row_count == 0 or self._on_task_selected_cb is None:
            return
        cell_under_cursor = self.coordinate_to_cell_key(self.cursor_coordinate)
        task_id = cell_under_cursor.row_key.value
        task = self._tasks[task_id]
        self._on_task_selected_cb(task)

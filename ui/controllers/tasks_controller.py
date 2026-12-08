import asyncio
import pathlib

from harness import project
from ui import components
from ui.controllers import agent_log_controller


PROJECT_FOLDER = "project"


class TasksController:
    """Has the tasks table show the open tasks the harness saved, and the preview the selected one."""

    def __init__(
        self,
        tasks_table: components.TasksTable,
        preview: components.AgentLog,
        agent_log: agent_log_controller.AgentLogController,
    ) -> None:
        self._tasks_table = tasks_table
        self._preview = preview
        self._agent_log = agent_log
        self._log_folder: pathlib.Path | None = None
        # asyncio drops a task nothing holds; the last one started is held here.
        self._showing_tasks: asyncio.Task[None] | None = None
        tasks_table.set_on_task_selected(self._set_task_selected)

    def set_log_folder(self, log_folder: pathlib.Path) -> None:
        self._log_folder = log_folder

    def start_showing_tasks(self) -> None:
        """For a caller that cannot await: show_tasks runs on the event loop by itself."""
        showing_tasks = self.show_tasks()
        self._showing_tasks = asyncio.create_task(showing_tasks)

    async def show_tasks(self) -> None:
        if self._log_folder is None:
            raise ValueError("Log folder not set")

        project_folder = self._log_folder / PROJECT_FOLDER
        try:
            # The ui adds no tasks, so the project it reads needs no roles.
            saved_project = project.Project.deserialize(project_folder, roles=[])
        except FileNotFoundError:
            # The harness has not saved the project yet, or is saving it now.
            return
        tasks = await saved_project.tasks()
        self._tasks_table.set_tasks(tasks)

    def _set_task_selected(self, task: project.Task) -> None:
        # The preview shows one thing: the selected agent's log would replace the task as it grows.
        self._agent_log.deselect_agent()
        title = f"task {task.id} for the {task.assignee}"
        self._preview.set_log(title, task.description)

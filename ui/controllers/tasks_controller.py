import asyncio
import pathlib

from harness import project
from ui import components
from ui.controllers import agent_log_controller


PROJECT_FOLDER = "project"
TASK_PREVIEW = """\
{description}

prerequisites:
{prerequisites}

expected outcomes:
{expected_outcomes}"""


class TasksController:
    """Has the tasks tree show the tasks the harness saved, and the preview the selected one."""

    def __init__(
        self,
        tasks_tree: components.TasksTree,
        preview: components.AgentLog,
        agent_log: agent_log_controller.AgentLogController,
    ) -> None:
        self._tasks_tree = tasks_tree
        self._preview = preview
        self._agent_log = agent_log
        self._log_folder: pathlib.Path | None = None
        # The goal the harness saved, once it has saved the project.
        self._goal = ""
        # asyncio drops a task nothing holds; the last one started is held here.
        self._showing_tasks: asyncio.Task[None] | None = None
        tasks_tree.set_on_task_selected(self._set_task_selected)
        tasks_tree.set_on_goal_selected(self._set_goal_selected)

    def set_log_folder(self, log_folder: pathlib.Path) -> None:
        self._log_folder = log_folder

    def start_showing_tasks(self) -> None:
        """For a caller that cannot await: show_tasks runs on the event loop by itself."""
        showing_tasks = self.show_tasks()
        self._showing_tasks = asyncio.create_task(showing_tasks)

    async def show_tasks(self) -> None:
        if self._log_folder is None:
            raise ValueError("Log folder not set")

        try:
            # The ui adds no tasks, so the project it reads needs no roles.
            saved_project = project.Project.deserialize(PROJECT_FOLDER, roles=[])
        except FileNotFoundError:
            # The harness has not saved the project yet, or is saving it now.
            return
        self._goal = saved_project.goal
        tasks = await saved_project.tasks()
        self._tasks_tree.set_tasks(tasks)

    def _set_task_selected(self, task: project.Task) -> None:
        # The preview shows one thing: the selected agent's log would replace the task as it grows.
        self._agent_log.deselect_agent()
        title = f"task {task.id} for the {task.assignee}"
        prerequisite_lines = [f"- {prerequisite}" for prerequisite in task.prerequisites]
        outcome_lines = [f"- {outcome}" for outcome in task.expected_outcomes]
        prerequisites = "\n".join(prerequisite_lines)
        expected_outcomes = "\n".join(outcome_lines)
        task_preview = TASK_PREVIEW.format(
            description=task.description,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
        )
        self._preview.set_log(title, task_preview)

    def _set_goal_selected(self) -> None:
        self._agent_log.deselect_agent()
        self._preview.set_log("goal", self._goal)

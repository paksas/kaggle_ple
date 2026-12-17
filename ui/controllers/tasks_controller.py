import asyncio
import pathlib

from harness import project
from harness import tasks
from ui import components
from ui.controllers import agent_log_controller


PROJECT_FOLDER = "project"
TASK_PREVIEW = """\
{description}

prerequisites:
{prerequisites}

waiting for:
{waiting_for}

expected outcomes:
{expected_outcomes}"""


def _producer_tasks(prerequisite: str, all_tasks: list[tasks.Task]) -> list[tasks.Task]:
    producer_tasks = [
        candidate_task
        for candidate_task in all_tasks
        if any(
            tasks.match_outcome_prerequisite(outcome, prerequisite)
            for outcome in candidate_task.expected_outcomes
        )
    ]
    return producer_tasks


def _consumer_tasks(outcome: str, all_tasks: list[tasks.Task]) -> list[tasks.Task]:
    consumer_tasks = [
        candidate_task
        for candidate_task in all_tasks
        if any(
            tasks.match_outcome_prerequisite(outcome, prerequisite)
            for prerequisite in candidate_task.prerequisites
        )
    ]
    return consumer_tasks


def _task_names(named_tasks: list[tasks.Task]) -> str:
    """Each task's first line of description with its status; none without tasks."""
    names: list[str] = []
    for named_task in named_tasks:
        first_line, _, _ = named_task.description.partition("\n")
        names.append(f"{first_line} [{named_task.status.value}]")
    names_text = "; ".join(names) if names else "none"
    return names_text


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
        # The goal and the task tree the harness saved, once it has saved the project.
        self._goal = ""
        self._task_tree = tasks.TaskTree([])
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
            saved_project = project.Project.deserialize(PROJECT_FOLDER)
        except FileNotFoundError:
            # The harness has not saved the project yet, or is saving it now.
            return
        self._goal = saved_project.goal
        self._task_tree = saved_project.task_tree
        saved_tasks = await saved_project.tasks()
        self._tasks_tree.set_tasks(saved_tasks)

    def _set_task_selected(self, task: tasks.Task) -> None:
        # The preview shows one thing: the selected agent's log would replace the task as it grows.
        self._agent_log.deselect_agent()
        title = f"task {task.id} for the {task.assignee}"
        all_tasks = self._task_tree.tasks
        prerequisite_lines: list[str] = []
        waiting_for_lines: list[str] = []
        for prerequisite in task.prerequisites:
            producer_tasks = _producer_tasks(prerequisite, all_tasks)
            producer_names = _task_names(producer_tasks)
            prerequisite_lines.append(f"- {prerequisite}\n  from: {producer_names}")
            is_produced = any(
                producer_task.status == tasks.TaskStatus.CLOSED for producer_task in producer_tasks
            )
            if not is_produced:
                waiting_for_lines.append(f"- {prerequisite}")
        outcome_lines: list[str] = []
        for outcome in task.expected_outcomes:
            consumer_tasks = _consumer_tasks(outcome, all_tasks)
            consumer_names = _task_names(consumer_tasks)
            outcome_lines.append(f"- {outcome}\n  for: {consumer_names}")
        prerequisites = "\n".join(prerequisite_lines)
        waiting_for = "\n".join(waiting_for_lines) if waiting_for_lines else "nothing"
        expected_outcomes = "\n".join(outcome_lines)
        task_preview = TASK_PREVIEW.format(
            description=task.description,
            prerequisites=prerequisites,
            waiting_for=waiting_for,
            expected_outcomes=expected_outcomes,
        )
        self._preview.set_log(title, task_preview)

    def _set_goal_selected(self) -> None:
        self._agent_log.deselect_agent()
        self._preview.set_log("goal", self._goal)

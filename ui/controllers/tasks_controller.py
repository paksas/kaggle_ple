import asyncio
import pathlib

from harness import project
from harness import tasks
from ui import components
from ui.controllers import agent_log_controller


PROJECT_FOLDER = "project"
# A task is named by its first line, cut to what the tasks list shows of it.
NAME_WIDTH = 80


def _stages(task_tree: tasks.TaskTree) -> list[list[tasks.Task]]:
    """The tasks in stages: a task is in the first stage after the stages of all the tasks it needs."""
    edges = task_tree.edges
    closed_node_ids: set[str] = set()

    def are_all_start_nodes_closed(node_id: str) -> bool:
        return all(
            start_node_id in closed_node_ids
            for start_node_id, end_node_id in edges
            if end_node_id == node_id
        )

    def is_next(node: tasks.Task) -> bool:
        return node.id not in closed_node_ids and are_all_start_nodes_closed(node.id)

    stages: list[list[tasks.Task]] = []
    open_nodes: list[tasks.Task] = [node for node in task_tree.tasks if is_next(node)]
    while open_nodes:
        stages.append(open_nodes)
        open_node_ids = [node.id for node in open_nodes]
        closed_node_ids.update(open_node_ids)
        open_nodes = [node for node in task_tree.tasks if is_next(node)]
    return stages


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


def _task_name(named_task: tasks.Task) -> str:
    first_line, _, _ = named_task.description.partition("\n")
    if len(first_line) > NAME_WIDTH:
        first_line = first_line[: NAME_WIDTH - 1] + "…"
    return first_line


def _prerequisite_rows(
    prerequisites: list[str], all_tasks: list[tasks.Task]
) -> list[components.ConnectorRow]:
    """A row for each task that produces a prerequisite, and one for a prerequisite no task
    produces; a prerequisite is met once a closed task produced it."""
    rows: list[components.ConnectorRow] = []
    for prerequisite in prerequisites:
        producer_tasks = _producer_tasks(prerequisite, all_tasks)
        is_met = any(
            producer_task.status == tasks.TaskStatus.CLOSED for producer_task in producer_tasks
        )
        if not producer_tasks:
            missing_row = components.ConnectorRow(
                connector=prerequisite, is_met=is_met, task="no task", task_status=""
            )
            rows.append(missing_row)
        for producer_task in producer_tasks:
            producer_name = _task_name(producer_task)
            producer_row = components.ConnectorRow(
                connector=prerequisite,
                is_met=is_met,
                task=producer_name,
                task_status=producer_task.status.value,
            )
            rows.append(producer_row)
    return rows


def _outcome_rows(
    producer_tasks: list[tasks.Task], all_tasks: list[tasks.Task]
) -> list[components.ConnectorRow]:
    """A row for each task that needs an outcome of the producers, and one for an outcome no task
    needs; an outcome is met once its producer is closed."""
    rows: list[components.ConnectorRow] = []
    for producer_task in producer_tasks:
        is_met = producer_task.status == tasks.TaskStatus.CLOSED
        for outcome in producer_task.expected_outcomes:
            consumer_tasks = _consumer_tasks(outcome, all_tasks)
            if not consumer_tasks:
                unneeded_row = components.ConnectorRow(
                    connector=outcome, is_met=is_met, task="no task", task_status=""
                )
                rows.append(unneeded_row)
            for consumer_task in consumer_tasks:
                consumer_name = _task_name(consumer_task)
                consumer_row = components.ConnectorRow(
                    connector=outcome,
                    is_met=is_met,
                    task=consumer_name,
                    task_status=consumer_task.status.value,
                )
                rows.append(consumer_row)
    return rows


class TasksController:
    """Has the tasks tree show the tasks the harness saved in stages, and the preview with the
    prerequisites and outcomes tables the selected stage or task."""

    def __init__(
        self,
        tasks_tree: components.TasksTree,
        preview: components.AgentLog,
        prerequisites_table: components.ConnectorsTable,
        outcomes_table: components.ConnectorsTable,
        agent_log: agent_log_controller.AgentLogController,
    ) -> None:
        self._tasks_tree = tasks_tree
        self._preview = preview
        self._prerequisites_table = prerequisites_table
        self._outcomes_table = outcomes_table
        self._agent_log = agent_log
        self._log_folder: pathlib.Path | None = None
        # The goal and the task tree the harness saved, once it has saved the project.
        self._goal = ""
        self._task_tree = tasks.TaskTree([])
        self._stages: list[list[tasks.Task]] = []
        # asyncio drops a task nothing holds; the last one started is held here.
        self._showing_tasks: asyncio.Task[None] | None = None
        tasks_tree.set_on_task_selected(self._set_task_selected)
        tasks_tree.set_on_stage_selected(self._set_stage_selected)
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
        self._stages = _stages(self._task_tree)
        self._tasks_tree.set_stages(self._stages)

    def hide_connectors(self) -> None:
        """The central panel is given to an agent's log."""
        self._prerequisites_table.hide()
        self._outcomes_table.hide()

    def _set_task_selected(self, task: tasks.Task) -> None:
        # The preview shows one thing: the selected agent's log would replace the task as it grows.
        self._agent_log.deselect_agent()
        title = f"task {task.id} for the {task.assignee}"
        all_tasks = self._task_tree.tasks
        prerequisite_rows = _prerequisite_rows(task.prerequisites, all_tasks)
        outcome_rows = _outcome_rows([task], all_tasks)
        self._prerequisites_table.set_connectors("prerequisites", prerequisite_rows)
        self._outcomes_table.set_connectors("outcomes", outcome_rows)
        self._preview.set_log(title, task.description)

    def _set_stage_selected(self, stage_index: int) -> None:
        self._agent_log.deselect_agent()
        stage_tasks = self._stages[stage_index]
        title = f"stage {stage_index + 1}"
        stage_prerequisites: list[str] = []
        for stage_task in stage_tasks:
            for prerequisite in stage_task.prerequisites:
                if prerequisite not in stage_prerequisites:
                    stage_prerequisites.append(prerequisite)
        all_tasks = self._task_tree.tasks
        prerequisite_rows = _prerequisite_rows(stage_prerequisites, all_tasks)
        outcome_rows = _outcome_rows(stage_tasks, all_tasks)
        self._prerequisites_table.set_connectors("prerequisites", prerequisite_rows)
        self._outcomes_table.set_connectors("outcomes", outcome_rows)
        task_lines: list[str] = []
        for stage_task in stage_tasks:
            stage_task_name = _task_name(stage_task)
            task_lines.append(f"- {stage_task_name} [{stage_task.status.value}]")
        stage_preview = "\n".join(task_lines)
        self._preview.set_log(title, stage_preview)

    def _set_goal_selected(self) -> None:
        self._agent_log.deselect_agent()
        self.hide_connectors()
        self._preview.set_log("goal", self._goal)

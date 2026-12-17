from typing import Callable

from rich import text
from textual import widgets
from textual.widgets import tree

from harness import logger
from harness import tasks
from ui.components.logs_view import state


OnTaskSelectedCb = Callable[[tasks.Task], None]
OnStageSelectedCb = Callable[[int], None]
OnGoalSelectedCb = Callable[[], None]

# The columns start this far from the tree's left edge, however deep the tree indents a task.
DESCRIPTION_WIDTH = 80
COLUMNS = "{assignee:<10}{prerequisites:>15}{outcomes:>10}"


class TasksTree(widgets.Tree[str]):
    """The goal with its tasks in stages, each task colored by its status; the stage or task the
    cursor is moved to is selected."""

    DEFAULT_CSS = """
    TasksTree { height: 25%; border: round $primary; border-title-color: $text; }
    """

    def __init__(self) -> None:
        super().__init__("goal")
        self.root.expand()
        column_names = COLUMNS.format(
            assignee="assignee", prerequisites="prerequisites", outcomes="outcomes"
        )
        goal = text.Text("goal")
        goal_row = self._row(self.root, goal, column_names)
        self.root.set_label(goal_row)
        self.border_title = "tasks"
        self._on_task_selected_cb: OnTaskSelectedCb | None = None
        self._on_stage_selected_cb: OnStageSelectedCb | None = None
        self._on_goal_selected_cb: OnGoalSelectedCb | None = None
        self._tasks: dict[str, tasks.Task] = {}
        # The ids of each stage's tasks the nodes were made for.
        self._stage_ids: list[list[str]] = []
        self._stage_nodes: list[tree.TreeNode[str]] = []
        self._task_nodes: dict[str, tree.TreeNode[str]] = {}
        # What the logs call the tasks that agents work on now.
        self._worked_on: list[str] = []

    def set_on_task_selected(self, callback: OnTaskSelectedCb) -> None:
        """The callback is given each task selected."""
        self._on_task_selected_cb = callback

    def set_on_stage_selected(self, callback: OnStageSelectedCb) -> None:
        """The callback is given the index of each stage selected."""
        self._on_stage_selected_cb = callback

    def set_on_goal_selected(self, callback: OnGoalSelectedCb) -> None:
        """The callback is called each time the goal is selected."""
        self._on_goal_selected_cb = callback

    def set_stages(self, stages: list[list[tasks.Task]]) -> None:
        """Shows each stage with its tasks; the nodes are made again only when a task changed stage."""
        stage_ids = [[task.id for task in stage] for stage in stages]
        if stage_ids != self._stage_ids:
            self._make_nodes(stages)
            self._stage_ids = stage_ids
        all_tasks = [task for stage in stages for task in stage]
        task_count = len(all_tasks)
        self.border_title = f"tasks: {task_count}"
        self._tasks = {task.id: task for task in all_tasks}
        self._show_tasks()

    def _make_nodes(self, stages: list[list[tasks.Task]]) -> None:
        self.root.remove_children()
        self._stage_nodes = []
        self._task_nodes = {}
        self.root.allow_expand = bool(stages)
        for stage_index, stage in enumerate(stages):
            stage_number = stage_index + 1
            stage_node = self.root.add(f"stage {stage_number}", expand=True)
            self._stage_nodes.append(stage_node)
            stage_name = text.Text(f"stage {stage_number}")
            no_columns = COLUMNS.format(assignee="", prerequisites="", outcomes="")
            stage_row = self._row(stage_node, stage_name, no_columns)
            stage_node.set_label(stage_row)
            for task in stage:
                task_node = stage_node.add(task.id, data=task.id, allow_expand=False)
                self._task_nodes[task.id] = task_node

    def set_agents(self, agents: list[state.AgentLog]) -> None:
        """Marks the tasks the agents have worked on."""
        task_logs = [task_log for agent in agents for task_log in agent.task_logs]
        self._worked_on = [task_log.task_id for task_log in task_logs if task_log.working]
        self._show_tasks()

    def _show_tasks(self) -> None:
        status_colors = {
            tasks.TaskStatus.NEW: "grey50",
            tasks.TaskStatus.OPEN: "yellow",
            tasks.TaskStatus.CLOSED: "green",
            tasks.TaskStatus.FAILED: "red",
        }
        for task_id, task in self._tasks.items():
            status = task.status
            # A loaded project has its open tasks new again, to start over; a task that is not
            # closed and that an agent has a log of is open. The logs know a task by the folder
            # the logger keeps its logs in.
            task_folder = logger.task_dir(task_id)
            if status == tasks.TaskStatus.NEW and task_folder.name in self._worked_on:
                status = tasks.TaskStatus.OPEN
            status_color = status_colors[status]
            # A node has one line; all of the description is shown once the task is selected.
            first_line, _, _ = task.description.partition("\n")
            description = text.Text(first_line, style=status_color)
            prerequisite_count = len(task.prerequisites)
            outcome_count = len(task.expected_outcomes)
            columns = COLUMNS.format(
                assignee=task.assignee, prerequisites=prerequisite_count, outcomes=outcome_count
            )
            task_node = self._task_nodes[task_id]
            task_row = self._row(task_node, description, columns)
            task_node.set_label(task_row)

    def _row(self, node: tree.TreeNode[str], description: text.Text, columns: str) -> text.Text:
        """The node's label: the description, cut or padded to end where the columns start, then the columns."""
        level_count = 0
        ancestor = node.parent
        while ancestor is not None:
            level_count += 1
            ancestor = ancestor.parent
        # The tree draws a guide for each level above the node, and an icon before a node that expands.
        icon_width = len(self.ICON_NODE) if node.allow_expand else 0
        label_start = level_count * self.guide_depth + icon_width
        description_cell = description.copy()
        description_cell.truncate(DESCRIPTION_WIDTH - label_start, overflow="ellipsis", pad=True)
        row = text.Text.assemble(description_cell, columns)
        return row

    def on_tree_node_highlighted(self, highlighted: widgets.Tree.NodeHighlighted[str]) -> None:
        # The cursor moves by itself too, when a task is added above it; only a move with the keys
        # selects.
        if self.has_focus:
            self._select_node(highlighted.node)

    def on_focus(self) -> None:
        self._select_node(self.cursor_node)

    def _select_node(self, node: tree.TreeNode[str] | None) -> None:
        if node is self.root:
            self._select_goal()
        elif node in self._stage_nodes:
            stage_index = self._stage_nodes.index(node)
            self._select_stage(stage_index)
        elif node is not None:
            self._select_task(node.data)

    def _select_stage(self, stage_index: int) -> None:
        if self._on_stage_selected_cb is not None:
            self._on_stage_selected_cb(stage_index)

    def _select_goal(self) -> None:
        if self._on_goal_selected_cb is not None:
            self._on_goal_selected_cb()

    def _select_task(self, task_id: str) -> None:
        if self._on_task_selected_cb is not None:
            task = self._tasks[task_id]
            self._on_task_selected_cb(task)

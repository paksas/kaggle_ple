from typing import Callable

from rich import text
from textual import widgets
from textual.widgets import tree

from harness import logger
from harness import project
from ui.components.logs_view import state


OnTaskSelectedCb = Callable[[project.Task], None]
OnGoalSelectedCb = Callable[[], None]


class TasksTree(widgets.Tree[str]):
    """The goal with the tasks it is broken down into, each under its parent and colored by its
    status; the task the cursor is moved to is selected."""

    DEFAULT_CSS = """
    TasksTree { height: 25%; border: round $primary; border-title-color: $text; }
    """

    def __init__(self) -> None:
        super().__init__("goal")
        self.root.expand()
        self.border_title = "tasks"
        self._on_task_selected_cb: OnTaskSelectedCb | None = None
        self._on_goal_selected_cb: OnGoalSelectedCb | None = None
        self._tasks: dict[str, project.Task] = {}
        self._task_nodes: dict[str, tree.TreeNode[str]] = {project.GOAL_ID: self.root}
        # What the logs call the tasks that agents work on now.
        self._worked_on: list[str] = []

    def set_on_task_selected(self, callback: OnTaskSelectedCb) -> None:
        """The callback is given each task selected."""
        self._on_task_selected_cb = callback

    def set_on_goal_selected(self, callback: OnGoalSelectedCb) -> None:
        """The callback is called each time the goal is selected."""
        self._on_goal_selected_cb = callback

    def set_tasks(self, tasks: list[project.Task]) -> None:
        """Adds a node for each task that has none, under the node of its parent."""
        task_count = len(tasks)
        self.border_title = f"tasks: {task_count}"
        for task in tasks:
            if task.id not in self._task_nodes:
                parent_node = self._task_nodes[task.parent_id]
                parent_node.allow_expand = True
                task_node = parent_node.add(task.id, data=task.id, expand=True, allow_expand=False)
                self._task_nodes[task.id] = task_node
        self._tasks = {task.id: task for task in tasks}
        self._show_statuses()

    def set_agents(self, agents: list[state.AgentLog]) -> None:
        """Marks the tasks the agents have worked on."""
        task_logs = [task_log for agent in agents for task_log in agent.task_logs]
        self._worked_on = [task_log.task_id for task_log in task_logs]
        self._show_statuses()

    def _show_statuses(self) -> None:
        status_colors = {
            project.TaskStatus.NEW: "grey50",
            project.TaskStatus.OPEN: "yellow",
            project.TaskStatus.CLOSED: "green",
            project.TaskStatus.FAILED: "red",
        }
        for task_id, task in self._tasks.items():
            status = task.status
            # A loaded project has its open tasks new again, to start over; a task that is not
            # closed and that an agent has a log of is open. The logs know a task by the folder
            # the logger keeps its logs in.
            task_folder = logger.task_dir(task_id)
            if status == project.TaskStatus.NEW and task_folder.name in self._worked_on:
                status = project.TaskStatus.OPEN
            status_color = status_colors[status]
            # A node has one line; all of the description is shown once the task is selected.
            first_line, _, _ = task.description.partition("\n")
            label = text.Text(first_line, style=status_color)
            label.truncate(80, overflow="ellipsis")
            task_node = self._task_nodes[task_id]
            task_node.set_label(label)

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
        elif node is not None:
            self._select_task(node.data)

    def _select_goal(self) -> None:
        if self._on_goal_selected_cb is not None:
            self._on_goal_selected_cb()

    def _select_task(self, task_id: str) -> None:
        if self._on_task_selected_cb is not None:
            task = self._tasks[task_id]
            self._on_task_selected_cb(task)

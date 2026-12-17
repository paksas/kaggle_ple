import datetime
import functools
from typing import Callable

from rich import text
from textual import widgets
from textual.widgets import tree

from ui.components.logs_view import state


OnAgentSelectedCb = Callable[[str], None]
OnTaskLogSelectedCb = Callable[[str, str, datetime.datetime], None]
SelectNode = Callable[[], None]


class AgentsTree(widgets.Tree[SelectNode]):
    """The agents, each with the tasks it worked on; what the cursor is on is selected."""

    def __init__(self) -> None:
        super().__init__("agents")
        self.show_root = False
        self._on_agent_selected_cb: OnAgentSelectedCb | None = None
        self._on_task_log_selected_cb: OnTaskLogSelectedCb | None = None
        self._agent_nodes: dict[str, tree.TreeNode[SelectNode]] = {}
        self._task_nodes: dict[tuple[str, str, datetime.datetime], tree.TreeNode[SelectNode]] = {}
        self._last_highlighted_node: tree.TreeNode[SelectNode] | None = None

    def set_on_agent_selected(self, callback: OnAgentSelectedCb) -> None:
        """The callback is given the name of each agent selected."""
        self._on_agent_selected_cb = callback

    def set_on_task_log_selected(self, callback: OnTaskLogSelectedCb) -> None:
        """The callback is given the agent's name, the task's id and when the agent took it, of each
        log selected."""
        self._on_task_log_selected_cb = callback

    def set_agents(self, agents: list[state.AgentLog]) -> None:
        """Adds the agents and the tasks that are not in the tree, and updates the others."""
        for agent in agents:
            agent_label = text.Text(agent.name)
            tasks_worked_on = [task_log for task_log in agent.task_logs if task_log.working]
            if tasks_worked_on:
                agent_label.append("  working", style="green")

            agent_node = self._agent_nodes.get(agent.name)
            if agent_node is None:
                select_agent = functools.partial(self._select_agent, agent.name)
                agent_node = self.root.add(agent_label, data=select_agent, expand=True)
                self._agent_nodes[agent.name] = agent_node
            else:
                agent_node.set_label(agent_label)

            for task_log in agent.task_logs:
                took = task_log.ended - task_log.started
                took_seconds = took.total_seconds()
                took_whole_seconds = round(took_seconds)
                took_rounded = datetime.timedelta(seconds=took_whole_seconds)
                description = text.Text(task_log.description)
                description.truncate(50, overflow="ellipsis")
                failed = task_log.last_level == "ERROR"
                color = "red" if failed else "default"
                label = text.Text.assemble(
                    f"{task_log.started:%H:%M:%S}  {took_rounded}  ",
                    description,
                    "  ",
                    (task_log.last_message, color),
                )
                if task_log.working:
                    label.stylize("orange1")

                # Agents can work on the same task, each with a log of its own, and an agent can
                # take a task again once a stopped run goes on.
                task_key = (agent.name, task_log.task_id, task_log.started)
                task_node = self._task_nodes.get(task_key)
                if task_node is None:
                    select_task_log = functools.partial(
                        self._select_task_log, agent.name, task_log.task_id, task_log.started
                    )
                    task_node = agent_node.add_leaf(label, data=select_task_log)
                    self._task_nodes[task_key] = task_node
                else:
                    task_node.set_label(label)

        # The tree has no cursor until it is given one: the first agent is selected then.
        if agents and self.cursor_line == -1:
            self.cursor_line = 0

    def on_tree_node_highlighted(
        self, highlighted: widgets.Tree.NodeHighlighted[SelectNode]
    ) -> None:
        # A node added above the cursor has its node highlighted again: nothing new is selected.
        if highlighted.node is self._last_highlighted_node:
            return
        self._last_highlighted_node = highlighted.node
        select_node = highlighted.node.data
        # Only the root, which is not shown, selects nothing.
        if select_node is not None:
            select_node()

    def on_focus(self) -> None:
        # The tree that gets the keys back selects what its cursor is on again.
        node_under_cursor = self.cursor_node
        if node_under_cursor is None:
            return
        select_node = node_under_cursor.data
        if select_node is not None:
            select_node()

    def _select_agent(self, agent_name: str) -> None:
        if self._on_agent_selected_cb is not None:
            self._on_agent_selected_cb(agent_name)

    def _select_task_log(self, agent_name: str, task_id: str, started: datetime.datetime) -> None:
        if self._on_task_log_selected_cb is not None:
            self._on_task_log_selected_cb(agent_name, task_id, started)

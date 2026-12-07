from textual import app
from textual import containers

from eval.ui.components.logs_view import agent_log
from eval.ui.components.logs_view import agents_tree
from eval.ui.components.logs_view import gantt
from eval.ui.components.logs_view import state


class LogsView(containers.Vertical):
    """The agents tree with the gantt beside it, above the log of one agent."""

    DEFAULT_CSS = """
    LogsView Horizontal { height: 1fr; }
    LogsView AgentsTree { width: 1fr; height: 100%; border: round $primary; }
    LogsView Gantt { width: 58; height: 100%; border: round $primary; border-title-color: $text; }
    LogsView AgentLog { height: 2fr; border: round $primary; border-title-color: $text; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.agents_tree = agents_tree.AgentsTree()
        self.gantt = gantt.Gantt()
        self.agent_log = agent_log.AgentLog()

    def compose(self) -> app.ComposeResult:
        with containers.Horizontal():
            yield self.agents_tree
            yield self.gantt
        yield self.agent_log

    def set_display_state(self, display_state: state.LogsState) -> None:
        self.agents_tree.set_agents(display_state.agents)
        self.gantt.set_agents(display_state.agents)

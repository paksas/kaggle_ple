from textual import app
from textual import containers

from ui.components import splitter
from ui.components.logs_view import agent_log
from ui.components.logs_view import agents_tree
from ui.components.logs_view import gantt
from ui.components.logs_view import connectors_table
from ui.components.logs_view import state


class LogsView(containers.Vertical):
    """The agents tree with the gantt beside it, above the log of one agent; for a task, the log
    is a node between its prerequisites on the left and its outcomes on the right."""

    DEFAULT_CSS = """
    LogsView Horizontal { height: 1fr; }
    LogsView AgentsTree { width: 1fr; height: 100%; border: round $primary; }
    LogsView Gantt { width: 58; height: 100%; border: round $primary; border-title-color: $text; }
    LogsView .central { height: 2fr; }
    LogsView ConnectorsTable {
        width: 1fr; height: 100%; border: round $primary; border-title-color: $text;
        display: none;
    }
    LogsView AgentLog {
        width: 1fr; height: 100%; border: round $primary; border-title-color: $text;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self.agents_tree = agents_tree.AgentsTree()
        self.gantt = gantt.Gantt()
        self.agent_log = agent_log.AgentLog()
        self.prerequisites_table = connectors_table.ConnectorsTable(
            connector_header="prerequisite", task_header="produced by"
        )
        self.outcomes_table = connectors_table.ConnectorsTable(
            connector_header="outcome", task_header="needed by"
        )

    def compose(self) -> app.ComposeResult:
        with containers.Horizontal():
            yield self.agents_tree
            gantt_splitter = splitter.Splitter(self.gantt, orientation="vertical")
            yield gantt_splitter
            yield self.gantt
        central = containers.Horizontal(
            self.prerequisites_table, self.agent_log, self.outcomes_table, classes="central"
        )
        central_splitter = splitter.Splitter(central, orientation="horizontal")
        yield central_splitter
        yield central

    def set_display_state(self, display_state: state.LogsState) -> None:
        self.agents_tree.set_agents(display_state.agent_logs)
        self.gantt.set_agents(display_state.agent_logs)

import dataclasses

from rich import text
from textual import widgets


@dataclasses.dataclass(frozen=True)
class ConnectorRow:
    """A connector, whether it is met, and one task at its other end; with no task there, the
    task is empty."""

    connector: str
    is_met: bool
    task: str
    task_status: str


class ConnectorsTable(widgets.DataTable, can_focus=False):
    """The connectors on one side of a node, each with the tasks at its other end colored by their
    status; hidden until it is given some."""

    def __init__(self, connector_header: str, task_header: str) -> None:
        super().__init__(show_cursor=False)
        self._connector_header = connector_header
        self._task_header = task_header

    def on_mount(self) -> None:
        self.add_column("met", key="met", width=3)
        self.add_column(self._connector_header, key="connector", width=27)
        self.add_column(self._task_header, key="task", width=27)

    def set_connectors(self, title: str, rows: list[ConnectorRow]) -> None:
        """Shows the rows under the title."""
        status_colors = {"new": "grey50", "open": "yellow", "closed": "green", "failed": "red"}
        self.border_title = title
        self.clear()
        shown_connector = None
        for row in rows:
            # A connector with several tasks at its other end is written once, on its first row.
            if row.connector == shown_connector:
                met_cell = text.Text("")
                connector_cell = text.Text("")
            else:
                met_cell = text.Text("yes", style="green") if row.is_met else text.Text("no", style="yellow")
                connector_cell = text.Text(row.connector)
            shown_connector = row.connector
            task_color = status_colors.get(row.task_status, "")
            task_cell = text.Text(row.task, style=task_color)
            self.add_row(met_cell, connector_cell, task_cell, height=None)
        self.display = True

    def hide(self) -> None:
        self.display = False

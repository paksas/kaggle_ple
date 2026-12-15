from textual import app
from textual import containers
from textual import widgets

from ui.components import logs_view
from ui.components import session_ui
from ui.components import splitter
from ui.components import tasks_tree


class HarnessUI(containers.Vertical):
    """The render tree of the ui: the session ui above the logs view of the display state."""

    def __init__(self, display_state: logs_view.LogsState) -> None:
        super().__init__()
        self._display_state = display_state
        self.session_ui = session_ui.SessionUI()
        self.logs_view = logs_view.LogsView()
        self.tasks_tree = tasks_tree.TasksTree()

    def set_display_state(self, display_state: logs_view.LogsState) -> None:
        self._display_state = display_state
        # Before the ui is on the screen there is nothing to show it in; on_mount shows it then.
        if self.is_mounted:
            self.logs_view.set_display_state(display_state)
            self.tasks_tree.set_agents(display_state.agent_logs)

    def compose(self) -> app.ComposeResult:
        header = widgets.Header()
        yield header
        yield self.session_ui
        yield self.logs_view
        tasks_tree_splitter = splitter.Splitter(self.tasks_tree, orientation="horizontal")
        yield tasks_tree_splitter
        yield self.tasks_tree
        footer = widgets.Footer()
        yield footer

    def on_mount(self) -> None:
        self.logs_view.set_display_state(self._display_state)
        self.tasks_tree.set_agents(self._display_state.agent_logs)

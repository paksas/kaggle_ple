import pathlib

from ui import components
from ui.controllers import agent_log_controller


class LogsController:
    """Has the ui show the logs of a log folder as they are on the disk."""

    def __init__(
        self,
        harness_ui: components.HarnessUI,
        agent_log: agent_log_controller.AgentLogController,
        log_folder: pathlib.Path,
    ) -> None:
        self._harness_ui = harness_ui
        self._agent_log = agent_log
        self._log_folder = log_folder

    def show_logs(self) -> None:
        state = components.LogsState.load(self._log_folder)
        self._harness_ui.set_display_state(state)
        self._agent_log.set_display_state(state)

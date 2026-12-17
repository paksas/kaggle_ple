import datetime
import pathlib

from ui import components
from ui.controllers import agent_log_controller


class LogsController:
    """Has the ui show the logs of a log folder as they are on the disk."""

    def __init__(
        self,
        harness_ui: components.HarnessUI,
        agent_log: agent_log_controller.AgentLogController,
    ) -> None:
        self._harness_ui = harness_ui
        self._agent_log = agent_log
        self._log_folder: pathlib.Path | None = None
        # No harness runs until the ui starts one.
        self._run_started: datetime.datetime | None = None

    def set_log_folder(self, log_folder: pathlib.Path) -> None:
        self._log_folder = log_folder

    def set_run_started(self, run_started: datetime.datetime | None) -> None:
        """When the harness the ui runs started, None while none runs; the logs are shown again."""
        self._run_started = run_started
        if self._log_folder is not None:
            self.show_logs()

    def show_logs(self) -> None:
        if self._log_folder is None:
            raise ValueError("Log folder not set")
        
        task_suite_task_name = self._log_folder.name
        state = components.LogsState.load(task_suite_task_name, self._run_started)
        self._harness_ui.set_display_state(state)
        self._agent_log.set_display_state(state)

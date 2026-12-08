import os
import tempfile
import unittest

from harness import logger
from ui import components
from ui import controllers


class LogsControllerTests(unittest.TestCase):

    def setUp(self):
        self._folder_before = os.getcwd()
        self._working_folder = tempfile.TemporaryDirectory()
        os.chdir(self._working_folder.name)

    def tearDown(self):
        logger.set_log_folder(None)
        os.chdir(self._folder_before)
        self._working_folder.cleanup()

    def test_show_logs_hands_the_logs_of_the_log_folder_to_the_ui_and_the_agent_log(self):
        states_of_the_ui = []
        states_of_the_agent_log = []

        class RecordingHarnessUI:
            def set_display_state(self, display_state: components.LogsState) -> None:
                states_of_the_ui.append(display_state)

        class RecordingAgentLogController:
            def set_display_state(self, display_state: components.LogsState) -> None:
                states_of_the_agent_log.append(display_state)

        logger.set_log_folder("roof-deck-design")
        log_folder = logger.root_dir()
        task_folder = logger.task_dir("7fc1406c")
        task_folder.mkdir(parents=True)
        log_path = task_folder / "worker.log"
        log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
        harness_ui = RecordingHarnessUI()
        agent_log_controller = RecordingAgentLogController()
        logs_controller = controllers.LogsController(harness_ui, agent_log_controller)
        logs_controller.set_log_folder(log_folder)

        logs_controller.show_logs()

        agent_names = [agent_log.name for agent_log in states_of_the_ui[0].agent_logs]
        self.assertEqual(agent_names, ["worker"])
        self.assertEqual(states_of_the_agent_log, states_of_the_ui)


if __name__ == "__main__":
    unittest.main()

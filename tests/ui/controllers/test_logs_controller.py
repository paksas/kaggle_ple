import pathlib
import tempfile
import unittest

from ui import components
from ui import controllers


class LogsControllerTests(unittest.TestCase):

    def test_show_logs_hands_the_logs_of_the_log_folder_to_the_ui_and_the_agent_log(self):
        states_of_the_ui = []
        states_of_the_agent_log = []

        class RecordingHarnessUI:
            def set_display_state(self, display_state: components.LogsState) -> None:
                states_of_the_ui.append(display_state)

        class RecordingAgentLogController:
            def set_display_state(self, display_state: components.LogsState) -> None:
                states_of_the_agent_log.append(display_state)

        with tempfile.TemporaryDirectory() as temp_folder:
            log_folder = pathlib.Path(temp_folder)
            log_path = log_folder / "runs" / "7fc1406c" / "worker.log"
            log_path.parent.mkdir(parents=True)
            log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
            harness_ui = RecordingHarnessUI()
            agent_log_controller = RecordingAgentLogController()
            logs_controller = controllers.LogsController(
                harness_ui, agent_log_controller, log_folder
            )

            logs_controller.show_logs()

        agent_names = [agent.name for agent in states_of_the_ui[0].agents]
        self.assertEqual(agent_names, ["worker"])
        self.assertEqual(states_of_the_agent_log, states_of_the_ui)


if __name__ == "__main__":
    unittest.main()

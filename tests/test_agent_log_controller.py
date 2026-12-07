import datetime
import pathlib
import unittest
from typing import Callable

from textual import app

from eval.ui import components
from eval.ui import controllers


class AgentLogControllerTests(unittest.IsolatedAsyncioTestCase):

    def test_shows_what_the_agent_selected_logged_on_its_tasks_one_after_the_other(self):
        on_agent_selected = []
        shown = []

        class RecordingAgentsTree:
            def set_on_agent_selected(self, callback: Callable[[str], None]) -> None:
                on_agent_selected.append(callback)

        class RecordingAgentLog:
            def set_log(self, title: str, log_text: str) -> None:
                shown.append((title, log_text))

        planner_log = components.TaskLog(
            path=pathlib.Path("runs/99999999/planner.log"),
            description="Plan the work.",
            started=datetime.datetime(2026, 12, 5, 16, 30, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 35, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:30:00,000 INFO took the task: Plan the work.\n",
        )
        tray_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        supports_log = components.TaskLog(
            path=pathlib.Path("runs/22222222/worker.log"),
            description="Size the supports.",
            started=datetime.datetime(2026, 12, 5, 16, 45, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 50, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log, supports_log])
        state = components.LogsState(agents=[planner, worker])
        agents_tree = RecordingAgentsTree()
        agent_log = RecordingAgentLog()
        controllers.AgentLogController(agents_tree, agent_log, display_state=state)

        on_agent_selected[0]("worker")

        self.assertEqual(
            shown,
            [
                (
                    "worker",
                    "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                    "2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
                )
            ],
        )

    def test_shows_nothing_before_an_agent_is_selected(self):
        shown = []

        class RecordingAgentsTree:
            def set_on_agent_selected(self, callback: Callable[[str], None]) -> None:
                pass

        class RecordingAgentLog:
            def set_log(self, title: str, log_text: str) -> None:
                shown.append((title, log_text))

        tray_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        worker = components.Agent(name="worker", task_logs=[tray_log])
        state = components.LogsState(agents=[])
        agents_tree = RecordingAgentsTree()
        agent_log = RecordingAgentLog()
        agent_log_controller = controllers.AgentLogController(
            agents_tree, agent_log, display_state=state
        )
        later_state = components.LogsState(agents=[worker])

        agent_log_controller.set_display_state(later_state)

        self.assertEqual(shown, [])

    def test_shows_the_log_of_the_selected_agent_again_when_the_display_state_is_set(self):
        on_agent_selected = []
        shown = []

        class RecordingAgentsTree:
            def set_on_agent_selected(self, callback: Callable[[str], None]) -> None:
                on_agent_selected.append(callback)

        class RecordingAgentLog:
            def set_log(self, title: str, log_text: str) -> None:
                shown.append((title, log_text))

        tray_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 40, 0),
            last_level="INFO",
            last_message="took the task: Route the cable tray.",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        grown_tray_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text=(
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:45:00,000 INFO finished the task:\n"
            ),
        )
        worker = components.Agent(name="worker", task_logs=[tray_log])
        grown_worker = components.Agent(name="worker", task_logs=[grown_tray_log])
        state = components.LogsState(agents=[worker])
        agents_tree = RecordingAgentsTree()
        agent_log = RecordingAgentLog()
        agent_log_controller = controllers.AgentLogController(
            agents_tree, agent_log, display_state=state
        )
        on_agent_selected[0]("worker")
        grown_state = components.LogsState(agents=[grown_worker])

        agent_log_controller.set_display_state(grown_state)

        self.assertEqual(
            shown[-1],
            (
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:45:00,000 INFO finished the task:\n",
            ),
        )

    async def test_in_the_ui_the_agent_log_shows_the_log_of_the_agent_the_cursor_is_on(self):
        planner_log = components.TaskLog(
            path=pathlib.Path("runs/99999999/planner.log"),
            description="Plan the work.",
            started=datetime.datetime(2026, 12, 5, 16, 30, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 35, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:30:00,000 INFO took the task: Plan the work.\n",
        )
        tray_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log])
        state = components.LogsState(agents=[planner, worker])
        logs_view = components.LogsView()
        controllers.AgentLogController(
            logs_view.agents_tree, logs_view.agent_log, display_state=state
        )

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield logs_view

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            logs_view.agents_tree.focus()
            logs_view.set_display_state(state)
            await pilot.pause()
            text_with_the_cursor_on_the_first_agent = logs_view.agent_log.text
            title_with_the_cursor_on_the_first_agent = logs_view.agent_log.border_title
            # Down from the planner to its task, and from that to the worker.
            await pilot.press("down")
            await pilot.press("down")
            await pilot.pause()

            self.assertEqual(text_with_the_cursor_on_the_first_agent, planner_log.text)
            self.assertEqual(title_with_the_cursor_on_the_first_agent, "planner")
            self.assertEqual(logs_view.agent_log.text, tray_log.text)
            self.assertEqual(logs_view.agent_log.border_title, "worker")


if __name__ == "__main__":
    unittest.main()

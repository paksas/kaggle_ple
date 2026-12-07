import datetime
import pathlib
import unittest

from textual import app
from textual import widgets

from eval.ui import app_core
from eval.ui import components


class HarnessUITests(unittest.IsolatedAsyncioTestCase):

    async def test_its_tree_is_a_header_the_session_ui_the_logs_and_a_footer(self):
        state = components.LogsState(agents=[])
        harness_ui = components.HarnessUI(display_state=state)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield harness_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()

            parts = harness_ui.query("Header, SessionUI, LogsView, Footer")
            part_types = [type(part) for part in parts]
            self.assertEqual(
                part_types,
                [widgets.Header, components.SessionUI, components.LogsView, widgets.Footer],
            )
            session_ui = harness_ui.query_one(components.SessionUI)
            self.assertIs(session_ui, harness_ui.session_ui)
            logs_view = harness_ui.query_one(components.LogsView)
            self.assertIs(logs_view, harness_ui.logs_view)

    async def test_shows_the_logs_of_the_display_state_it_was_made_with(self):
        worker_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        worker = components.Agent(name="worker", task_logs=[worker_log])
        state = components.LogsState(agents=[worker])
        harness_ui = components.HarnessUI(display_state=state)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield harness_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()

            agent_nodes = harness_ui.logs_view.agents_tree.root.children
            shown_agents = [agent_node.data for agent_node in agent_nodes]
            self.assertEqual(shown_agents, ["worker"])

    async def test_shows_the_logs_of_a_display_state_set_while_it_is_on_the_screen(self):
        worker_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        validator_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/validator.log"),
            description="Check the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 45, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 50, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:45:00,000 INFO took the task: Check the cable tray.\n",
        )
        state = components.LogsState(agents=[])
        harness_ui = components.HarnessUI(display_state=state)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield harness_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agent_nodes = harness_ui.logs_view.agents_tree.root.children
            shown_agents_at_first = [agent_node.data for agent_node in agent_nodes]
            worker = components.Agent(name="worker", task_logs=[worker_log])
            validator = components.Agent(name="validator", task_logs=[validator_log])
            later_state = components.LogsState(agents=[worker, validator])
            harness_ui.set_display_state(later_state)
            await pilot.pause()

            shown_agents = [agent_node.data for agent_node in agent_nodes]
            self.assertEqual(shown_agents_at_first, [])
            self.assertEqual(shown_agents, ["worker", "validator"])

    async def test_shows_the_logs_of_a_display_state_set_before_it_is_on_the_screen(self):
        worker_log = components.TaskLog(
            path=pathlib.Path("runs/11111111/worker.log"),
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        state = components.LogsState(agents=[])
        harness_ui = components.HarnessUI(display_state=state)
        worker = components.Agent(name="worker", task_logs=[worker_log])
        later_state = components.LogsState(agents=[worker])
        harness_ui.set_display_state(later_state)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield harness_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()

            agent_nodes = harness_ui.logs_view.agents_tree.root.children
            shown_agents = [agent_node.data for agent_node in agent_nodes]
            self.assertEqual(shown_agents, ["worker"])

    async def test_in_the_app_the_keys_go_to_the_logs_while_the_session_ui_is_hidden(self):
        state = components.LogsState(agents=[])
        harness_ui = components.HarnessUI(display_state=state)
        harness_app = app_core.HarnessApp(ui=harness_ui)

        async with harness_app.run_test() as pilot:
            await pilot.pause()

            self.assertFalse(harness_ui.session_ui.display)
            self.assertIs(harness_app.focused, harness_ui.logs_view.agents_tree)

    async def test_in_the_app_the_keys_go_to_the_session_ui_while_it_is_shown(self):
        state = components.LogsState(agents=[])
        harness_ui = components.HarnessUI(display_state=state)
        harness_ui.session_ui.set_tasks(["cooling-water-flush-plan", "roof-deck-design"])
        harness_ui.session_ui.show(True)
        harness_app = app_core.HarnessApp(ui=harness_ui)

        async with harness_app.run_test() as pilot:
            await pilot.pause()

            self.assertIsInstance(harness_app.focused, components.Dropdown)


if __name__ == "__main__":
    unittest.main()

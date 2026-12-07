import datetime
import pathlib
import tempfile
import unittest

from textual import app

from ui import components


class LogsViewTests(unittest.IsolatedAsyncioTestCase):

    async def test_its_tree_is_the_agents_tree_the_gantt_and_the_agent_log(self):
        logs_view = components.LogsView()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield logs_view

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()

            parts = logs_view.query("AgentsTree, Gantt, AgentLog")
            parts_in_order = list(parts)
            self.assertEqual(
                parts_in_order, [logs_view.agents_tree, logs_view.gantt, logs_view.agent_log]
            )
            # The gantt is beside the agents tree and as tall, and the agent log below the two.
            tree_region = logs_view.agents_tree.region
            self.assertEqual(logs_view.gantt.region.y, tree_region.y)
            self.assertGreater(logs_view.gantt.region.x, tree_region.x)
            self.assertEqual(logs_view.gantt.region.height, tree_region.height)
            self.assertGreaterEqual(logs_view.agent_log.region.y, tree_region.bottom)

    async def test_gives_each_agent_of_the_state_a_node_in_the_tree_and_a_lane_in_the_gantt(self):
        planner_log = components.TaskLog(
            task_id="99999999",
            description="Plan the work.",
            started=datetime.datetime(2026, 12, 5, 16, 30, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 35, 0),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:30:00,000 INFO took the task: Plan the work.\n",
        )
        tray_log = components.TaskLog(
            task_id="11111111",
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log])
        state = components.LogsState(agents=[planner, worker])
        logs_view = components.LogsView()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield logs_view

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            logs_view.set_display_state(state)
            await pilot.pause()

            tree_agents = [agent_node.data for agent_node in logs_view.agents_tree.root.children]
            gantt_agents = [row_key.value for row_key in logs_view.gantt.rows]
            self.assertEqual(tree_agents, ["planner", "worker"])
            self.assertEqual(gantt_agents, ["planner", "worker"])


class LogsStateTests(unittest.TestCase):

    def test_load_reads_the_agent_and_the_description_times_last_record_and_text_of_its_task(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            task_folder = log_folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_text = (
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: 7fc1406c-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Read the drawing sheets.}\n"
                "2026-12-05 16:38:53,480 DEBUG briefing:\n"
                "The goal:\n"
                "Route the cable tray.\n"
                "2026-12-05 16:39:10,002 INFO finished the task:\n"
                "Done.\n"
            )
            log_path.write_text(log_text)

            state = components.LogsState.load(log_folder)

        expected_log = components.TaskLog(
            task_id="7fc1406c-7312-4c5d-bab1-304065a20d7a",
            description="Read the drawing sheets.",
            started=datetime.datetime(2026, 12, 5, 16, 38, 53, 471000),
            ended=datetime.datetime(2026, 12, 5, 16, 39, 10, 2000),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text=log_text,
        )
        expected_agent = components.Agent(name="worker", task_logs=[expected_log])
        self.assertEqual(state.agents, [expected_agent])

    def test_load_reads_a_task_its_agent_has_not_said_the_end_of_as_worked_on(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            task_folder = log_folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: 7fc1406c-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Read the drawing sheets.}\n"
                "2026-12-05 16:38:59,120 DEBUG calls bash\n"
            )

            state = components.LogsState.load(log_folder)

        loaded_log = state.agents[0].task_logs[0]
        self.assertTrue(loaded_log.working)

    def test_load_reads_a_log_that_ends_with_an_error_as_not_worked_on(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            session_folder = log_folder / "runs" / "session"
            session_folder.mkdir(parents=True)
            log_path = session_folder / "session.log"
            log_path.write_text(
                "2026-12-05 16:40:00,000 ERROR Agent loop error: LookupError('no task 12')\n"
            )

            state = components.LogsState.load(log_folder)

        loaded_log = state.agents[0].task_logs[0]
        self.assertFalse(loaded_log.working)

    def test_load_keeps_the_first_line_of_a_longer_description(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            task_folder = log_folder / "runs" / "e1d4cd2d-00b7-4e0c-bde8-5984c25a85d3"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "planner.log"
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: e1d4cd2d-00b7-4e0c-bde8-5984c25a85d3; assignee: planner; "
                "description: Review the project.\n"
                "Add the tasks that are left.}\n"
                "2026-12-05 16:38:54,077 INFO finished the task:\n"
                "Done.\n"
            )

            state = components.LogsState.load(log_folder)

        loaded_log = state.agents[0].task_logs[0]
        self.assertEqual(loaded_log.description, "Review the project.")

    def test_load_does_not_take_a_time_inside_a_message_for_a_record(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            task_folder = log_folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: 7fc1406c-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Read the drawing sheets.}\n"
                "2026-12-05 16:39:10,002 DEBUG the tool returned:\n"
                "2026-12-05 18:00:00,000 is when the drawing was issued\n"
            )

            state = components.LogsState.load(log_folder)

        loaded_log = state.agents[0].task_logs[0]
        self.assertEqual(loaded_log.ended, datetime.datetime(2026, 12, 5, 16, 39, 10, 2000))

    def test_load_puts_the_agent_that_started_first_first(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            later_folder = log_folder / "runs" / "11111111-7312-4c5d-bab1-304065a20d7a"
            later_folder.mkdir(parents=True)
            later_log_path = later_folder / "worker.log"
            later_log_path.write_text(
                "2026-12-05 16:40:00,000 INFO took the task: "
                "{id: 11111111-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Route the cable tray.}\n"
            )
            earlier_folder = log_folder / "runs" / "99999999-00b7-4e0c-bde8-5984c25a85d3"
            earlier_folder.mkdir()
            earlier_log_path = earlier_folder / "planner.log"
            earlier_log_path.write_text(
                "2026-12-05 16:30:00,000 INFO took the task: "
                "{id: 99999999-00b7-4e0c-bde8-5984c25a85d3; assignee: planner; "
                "description: Plan the work.}\n"
            )

            state = components.LogsState.load(log_folder)

        agent_names = [agent.name for agent in state.agents]
        self.assertEqual(agent_names, ["planner", "worker"])

    def test_load_divides_the_logs_of_an_agent_into_its_tasks_the_one_taken_first_first(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            later_folder = log_folder / "runs" / "11111111-7312-4c5d-bab1-304065a20d7a"
            later_folder.mkdir(parents=True)
            later_log_path = later_folder / "worker.log"
            later_log_path.write_text(
                "2026-12-05 16:45:00,000 INFO took the task: "
                "{id: 11111111-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Size the supports.}\n"
            )
            earlier_folder = log_folder / "runs" / "99999999-00b7-4e0c-bde8-5984c25a85d3"
            earlier_folder.mkdir()
            earlier_log_path = earlier_folder / "worker.log"
            earlier_log_path.write_text(
                "2026-12-05 16:40:00,000 INFO took the task: "
                "{id: 99999999-00b7-4e0c-bde8-5984c25a85d3; assignee: worker; "
                "description: Route the cable tray.}\n"
            )

            state = components.LogsState.load(log_folder)

        agent_names = [agent.name for agent in state.agents]
        worker = state.agents[0]
        descriptions = [task_log.description for task_log in worker.task_logs]
        self.assertEqual(agent_names, ["worker"])
        self.assertEqual(descriptions, ["Route the cable tray.", "Size the supports."])

    def test_load_skips_a_log_nothing_was_logged_to(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)
            session_folder = log_folder / "runs" / "session"
            session_folder.mkdir(parents=True)
            log_path = session_folder / "session.log"
            log_path.write_text("")

            state = components.LogsState.load(log_folder)

        self.assertEqual(state.agents, [])

    def test_load_reads_nothing_from_a_folder_without_logs(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder)

            state = components.LogsState.load(log_folder)

        self.assertEqual(state.agents, [])

    def test_load_reads_nothing_from_a_folder_that_is_not_there(self):
        with tempfile.TemporaryDirectory() as folder:
            log_folder = pathlib.Path(folder) / "logs" / "20261207-141500"

            state = components.LogsState.load(log_folder)

        self.assertEqual(state.agents, [])


if __name__ == "__main__":
    unittest.main()

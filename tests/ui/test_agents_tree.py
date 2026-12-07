import datetime
import unittest

from textual import app

from ui import components


class AgentsTreeTests(unittest.IsolatedAsyncioTestCase):

    async def test_has_a_node_for_each_agent_with_a_leaf_for_each_of_its_tasks(self):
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
        supports_log = components.TaskLog(
            task_id="22222222",
            description="Size the supports.",
            started=datetime.datetime(2026, 12, 5, 16, 45, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 50, 30),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log, supports_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([planner, worker])
            await pilot.pause()

            agent_nodes = agents_tree.root.children
            agent_labels = [agent_node.label.plain for agent_node in agent_nodes]
            worker_node = agent_nodes[1]
            task_labels = [task_node.label.plain for task_node in worker_node.children]
            self.assertEqual(agent_labels, ["planner", "worker"])
            self.assertTrue(worker_node.is_expanded)
            self.assertEqual(
                task_labels,
                [
                    "16:40:00  0:05:00  Route the cable tray.  finished the task:",
                    "16:45:00  0:05:30  Size the supports.  finished the task:",
                ],
            )

    async def test_adds_a_leaf_for_a_task_given_later_and_keeps_the_cursor_where_it_is(self):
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
        supports_log = components.TaskLog(
            task_id="22222222",
            description="Size the supports.",
            started=datetime.datetime(2026, 12, 5, 16, 45, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 50, 0),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log])
        worker_later = components.Agent(name="worker", task_logs=[tray_log, supports_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.focus()
            agents_tree.set_agents([planner, worker])
            await pilot.pause()
            # Down from the planner to its task, and from that to the worker.
            await pilot.press("down")
            await pilot.press("down")
            await pilot.pause()
            node_with_the_cursor = agents_tree.cursor_node
            agents_tree.set_agents([planner, worker_later])
            await pilot.pause()

            agent_nodes = agents_tree.root.children
            agent_labels = [agent_node.label.plain for agent_node in agent_nodes]
            worker_node = agent_nodes[1]
            task_labels = [task_node.label.plain for task_node in worker_node.children]
            self.assertEqual(agent_labels, ["planner", "worker"])
            self.assertEqual(
                task_labels,
                [
                    "16:40:00  0:05:00  Route the cable tray.  finished the task:",
                    "16:45:00  0:05:00  Size the supports.  finished the task:",
                ],
            )
            self.assertIs(node_with_the_cursor, worker_node)
            self.assertIs(agents_tree.cursor_node, worker_node)

    async def test_updates_the_leaf_of_a_task_whose_log_has_grown(self):
        tray_log = components.TaskLog(
            task_id="11111111",
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 40, 0),
            working=False,
            last_level="INFO",
            last_message="took the task: Route the cable tray.",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        grown_tray_log = components.TaskLog(
            task_id="11111111",
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text=(
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:45:00,000 INFO finished the task:\n"
                "Done.\n"
            ),
        )
        worker = components.Agent(name="worker", task_logs=[tray_log])
        grown_worker = components.Agent(name="worker", task_logs=[grown_tray_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([worker])
            await pilot.pause()
            agents_tree.set_agents([grown_worker])
            await pilot.pause()

            worker_node = agents_tree.root.children[0]
            task_labels = [task_node.label.plain for task_node in worker_node.children]
            self.assertEqual(
                task_labels, ["16:40:00  0:05:00  Route the cable tray.  finished the task:"]
            )

    async def test_shows_the_last_record_of_a_task_that_ends_with_an_error_in_red(self):
        session_log = components.TaskLog(
            task_id="session",
            description="Agent loop error: LookupError('there is no task 12')",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 40, 0),
            working=False,
            last_level="ERROR",
            last_message="Agent loop error: LookupError('there is no task 12')",
            text="2026-12-05 16:40:00,000 ERROR Agent loop error: LookupError('no task 12')\n",
        )
        session = components.Agent(name="session", task_logs=[session_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([session])
            await pilot.pause()

            session_node = agents_tree.root.children[0]
            task_label = session_node.children[0].label
            last_record_span = task_label.spans[-1]
            last_record = task_label.plain[last_record_span.start : last_record_span.end]
            self.assertEqual(last_record, "Agent loop error: LookupError('there is no task 12')")
            self.assertEqual(last_record_span.style, "red")

    async def test_cuts_a_description_longer_than_50_characters_short(self):
        tray_log = components.TaskLog(
            task_id="11111111",
            description="Route the cable tray from the switchgear room to the pump house roof.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        worker = components.Agent(name="worker", task_logs=[tray_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([worker])
            await pilot.pause()

            worker_node = agents_tree.root.children[0]
            task_label = worker_node.children[0].label
            self.assertEqual(
                task_label.plain,
                "16:40:00  0:05:00  Route the cable tray from the switchgear room to …"
                "  finished the task:",
            )

    async def test_says_which_agents_are_working(self):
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
        supports_log = components.TaskLog(
            task_id="22222222",
            description="Size the supports.",
            started=datetime.datetime(2026, 12, 5, 16, 45, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 46, 0),
            working=True,
            last_level="DEBUG",
            last_message="calls read_file",
            text="2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log, supports_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([planner, worker])
            await pilot.pause()

            agent_nodes = agents_tree.root.children
            agent_labels = [agent_node.label.plain for agent_node in agent_nodes]
            self.assertEqual(agent_labels, ["planner", "worker  working"])

    async def test_no_longer_says_that_an_agent_is_working_once_its_task_has_ended(self):
        working_log = components.TaskLog(
            task_id="11111111",
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 41, 0),
            working=True,
            last_level="DEBUG",
            last_message="calls read_file",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        ended_log = components.TaskLog(
            task_id="11111111",
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 45, 0),
            working=False,
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        working_worker = components.Agent(name="worker", task_logs=[working_log])
        done_worker = components.Agent(name="worker", task_logs=[ended_log])
        agents_tree = components.AgentsTree()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([working_worker])
            await pilot.pause()
            label_while_working = agents_tree.root.children[0].label.plain
            agents_tree.set_agents([done_worker])
            await pilot.pause()

            self.assertEqual(label_while_working, "worker  working")
            self.assertEqual(agents_tree.root.children[0].label.plain, "worker")

    async def test_selects_the_first_agent_when_it_is_given_agents(self):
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
        agents_tree = components.AgentsTree()
        selected_agent_names = []
        agents_tree.set_on_agent_selected(selected_agent_names.append)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([planner, worker])
            await pilot.pause()

        self.assertEqual(selected_agent_names, ["planner"])

    async def test_gives_the_callback_the_agent_of_the_node_or_the_task_the_cursor_is_on(self):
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
        agents_tree = components.AgentsTree()
        selected_agent_names = []
        agents_tree.set_on_agent_selected(selected_agent_names.append)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.focus()
            agents_tree.set_agents([planner, worker])
            await pilot.pause()
            # Down from the planner to its task, from that to the worker, and to the worker's task.
            await pilot.press("down")
            await pilot.pause()
            await pilot.press("down")
            await pilot.pause()
            await pilot.press("down")
            await pilot.pause()

        self.assertEqual(selected_agent_names, ["planner", "planner", "worker", "worker"])

    async def test_has_no_node_and_selects_no_agent_without_agents(self):
        agents_tree = components.AgentsTree()
        selected_agent_names = []
        agents_tree.set_on_agent_selected(selected_agent_names.append)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agents_tree

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agents_tree.set_agents([])
            await pilot.pause()

            agent_nodes = list(agents_tree.root.children)
            self.assertEqual(agent_nodes, [])
            self.assertEqual(selected_agent_names, [])


if __name__ == "__main__":
    unittest.main()

import datetime
import pathlib
import unittest

from rich import text
from textual import app

from eval.ui import components


class GanttTests(unittest.IsolatedAsyncioTestCase):

    async def test_has_a_lane_for_each_agent_with_its_tasks_on_the_time_axis_the_logs_span(self):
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
            ended=datetime.datetime(2026, 12, 5, 16, 44, 0),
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
        gantt = components.Gantt()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield gantt

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            gantt.set_agents([planner, worker])
            await pilot.pause()

            worker_name = gantt.get_cell("worker", "agent")
            worker_lane = gantt.get_cell("worker", "timeline")
            self.assertEqual(gantt.row_count, 2)
            self.assertEqual(gantt.border_title, "16:30:00 to 16:50:00")
            self.assertEqual(worker_name, "worker")
            # The axis is 20 minutes long and the lane 40 cells, so a cell is half a minute.
            self.assertEqual(worker_lane.plain, " " * 40)
            self.assertEqual(
                worker_lane.spans, [text.Span(20, 28, "reverse"), text.Span(30, 40, "reverse")]
            )

    async def test_moves_the_tasks_when_a_later_task_makes_the_axis_longer(self):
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
            ended=datetime.datetime(2026, 12, 5, 16, 50, 0),
            last_level="INFO",
            last_message="finished the task:",
            text="2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log])
        gantt = components.Gantt()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield gantt

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            gantt.set_agents([planner])
            await pilot.pause()
            planner_lane_at_first = gantt.get_cell("planner", "timeline")
            gantt.set_agents([planner, worker])
            await pilot.pause()

            planner_lane = gantt.get_cell("planner", "timeline")
            self.assertEqual(gantt.row_count, 2)
            self.assertEqual(planner_lane_at_first.spans, [text.Span(0, 40, "reverse")])
            self.assertEqual(planner_lane.spans, [text.Span(0, 10, "reverse")])

    async def test_draws_a_task_that_ends_with_an_error_in_red(self):
        session_log = components.TaskLog(
            path=pathlib.Path("runs/session/session.log"),
            description="Agent loop error: LookupError('there is no task 12')",
            started=datetime.datetime(2026, 12, 5, 16, 40, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 40, 0),
            last_level="ERROR",
            last_message="Agent loop error: LookupError('there is no task 12')",
            text="2026-12-05 16:40:00,000 ERROR Agent loop error: LookupError('no task 12')\n",
        )
        session = components.Agent(name="session", task_logs=[session_log])
        gantt = components.Gantt()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield gantt

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            gantt.set_agents([session])
            await pilot.pause()

            session_lane = gantt.get_cell("session", "timeline")
            # A task that took no time still has a cell.
            self.assertEqual(session_lane.spans, [text.Span(0, 1, "on red")])

    async def test_gives_a_task_that_starts_at_the_end_of_the_axis_the_last_cell(self):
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
            started=datetime.datetime(2026, 12, 5, 16, 35, 0),
            ended=datetime.datetime(2026, 12, 5, 16, 35, 0),
            last_level="INFO",
            last_message="took the task: Route the cable tray.",
            text="2026-12-05 16:35:00,000 INFO took the task: Route the cable tray.\n",
        )
        planner = components.Agent(name="planner", task_logs=[planner_log])
        worker = components.Agent(name="worker", task_logs=[tray_log])
        gantt = components.Gantt()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield gantt

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            gantt.set_agents([planner, worker])
            await pilot.pause()

            worker_lane = gantt.get_cell("worker", "timeline")
            self.assertEqual(worker_lane.spans, [text.Span(39, 40, "reverse")])

    async def test_has_no_lane_without_agents_and_takes_no_keys(self):
        gantt = components.Gantt()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield gantt

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            gantt.set_agents([])
            await pilot.pause()

            self.assertEqual(gantt.row_count, 0)
            self.assertFalse(gantt.focusable)


if __name__ == "__main__":
    unittest.main()

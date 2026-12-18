import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from harness import harness
from harness import project
from harness import tasks


class HarnessLoopTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        plan_work_patch = patch.object(harness.agents, "plan_work", new_callable=AsyncMock)
        do_work_patch = patch.object(harness.agents, "do_work", new_callable=AsyncMock)
        self._plan_work = plan_work_patch.start()
        self._do_work = do_work_patch.start()

    def tearDown(self):
        patch.stopall()

    async def test_loop_returns_the_planners_summary(self):
        task_project = project.Project(goal="route the tray")
        self._plan_work.return_value = MagicMock(error="", summary="the tray is routed")
        session = MagicMock()
        session.time_left.return_value = None

        loop_result = await harness.harness_loop(session, task_project, MagicMock())

        self.assertEqual(loop_result, "the tray is routed")

    async def test_a_task_is_closed_when_its_outcome_holds(self):
        outcome = AsyncMock(return_value=None)
        task_project = project.Project(goal="route the tray")
        route = tasks.Task("route", "worker", [], [outcome], id="route")
        task_project.task_tree.add_node(route)
        self._plan_work.side_effect = [
            MagicMock(error="", summary=""),
            MagicMock(error="", summary="the tray is routed"),
        ]
        self._do_work.return_value = MagicMock(error="")
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, MagicMock())

        outcome.assert_awaited_once_with()
        self.assertEqual(route.status, tasks.TaskStatus.CLOSED)

    async def test_a_task_is_failed_with_every_error_its_outcomes_return(self):
        route_outcome = AsyncMock(return_value="no route.csv")
        sizes_outcome = AsyncMock(return_value="no sizes.csv")
        task_project = project.Project(goal="route the tray")
        route = tasks.Task("route", "worker", [], [route_outcome, sizes_outcome], id="route")
        task_project.task_tree.add_node(route)
        self._plan_work.side_effect = [
            MagicMock(error="", summary=""),
            MagicMock(error="", summary="the tray is routed"),
        ]
        self._do_work.return_value = MagicMock(error="")
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, MagicMock())

        self.assertEqual(route.status, tasks.TaskStatus.FAILED)
        self.assertEqual(route.error, "no route.csv\nno sizes.csv")


class TaskManagerTests(unittest.TestCase):

    def test_get_next_task_lends_the_task_after_the_closed_one_and_closes_it(self):
        task_project = project.Project(goal="route the tray")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"], status=tasks.TaskStatus.CLOSED,
        )
        task_c = tasks.Task(
            id="c", description="route", assignee="worker",
            prerequisites=["sizes"], expected_outcomes=["route"],
        )
        task_b = tasks.Task(
            id="b", description="size", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["sizes"],
        )
        task_project.task_tree.add_node(task_a)
        task_project.task_tree.add_node(task_c)
        task_project.task_tree.add_node(task_b)
        task_project.task_tree.connect_nodes(task_a, task_b)
        task_project.task_tree.connect_nodes(task_b, task_c)
        task_mgr = harness.TaskManager(task_project)

        with task_mgr.get_next_task("worker") as task_operator:
            lent_task = task_operator.task

        self.assertIs(lent_task, task_b)
        self.assertEqual(task_b.status, tasks.TaskStatus.CLOSED)

    def test_get_next_task_leaves_a_task_failed_in_the_work_failed(self):
        task_project = project.Project(goal="route the tray")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_project.task_tree.add_node(task_a)
        task_mgr = harness.TaskManager(task_project)

        with task_mgr.get_next_task("worker") as task_operator:
            task_operator.fail("scanned sheets")

        self.assertEqual(task_a.status, tasks.TaskStatus.FAILED)
        self.assertEqual(task_a.error, "scanned sheets")

    def test_get_next_task_raises_when_no_task_is_ready(self):
        task_project = project.Project(goal="route the tray")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"], status=tasks.TaskStatus.FAILED,
        )
        task_b = tasks.Task(
            id="b", description="size", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["sizes"],
        )
        task_project.task_tree.add_node(task_a)
        task_project.task_tree.add_node(task_b)
        task_project.task_tree.connect_nodes(task_a, task_b)
        task_mgr = harness.TaskManager(task_project)

        with self.assertRaises(LookupError):
            with task_mgr.get_next_task("worker"):
                pass


if __name__ == "__main__":
    unittest.main()

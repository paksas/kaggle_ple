import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import project
from harness import tasks
from harness.agents import planner


class PlanWorkTests(unittest.IsolatedAsyncioTestCase):

    async def test_a_new_task_goes_between_the_failed_task_and_the_one_before_it(self):
        draw = tasks.Task("draw", "draw", "worker", [], ["drawing"], tasks.TaskStatus.CLOSED)
        route = tasks.Task("route", "route", "worker", ["drawing"], ["route"], tasks.TaskStatus.FAILED, "no sizes")
        check = tasks.Task("check", "check", "worker", ["route"], ["report"])
        task_project = project.Project(goal="route the tray")
        for task in (draw, route, check):
            tasks.AddTaskDiff(task).apply(task_project.task_tree)
        executor = MagicMock()
        executor.step = AsyncMock(return_value="size the tray")

        result = await planner.plan_work(executor, task_project, MagicMock(), MagicMock())
        for diff in result.plan_diffs:
            diff.apply(task_project.task_tree)

        size = task_project.task_tree.tasks[-1]
        self.assertEqual(size.description, "size the tray")
        self.assertCountEqual(
            task_project.task_tree.edges, [("draw", size.id), (size.id, "route"), ("route", "check")]
        )
        self.assertEqual(route.status, tasks.TaskStatus.NEW)

    async def test_a_new_task_that_changes_the_rest_of_the_tree_is_refused(self):
        draw = tasks.Task("draw", "draw", "worker", [], ["drawing"], tasks.TaskStatus.CLOSED)
        route = tasks.Task("route", "route", "worker", ["drawing"], ["route"], tasks.TaskStatus.FAILED, "no sizes")
        task_project = project.Project(goal="route the tray")
        for task in (draw, route):
            tasks.AddTaskDiff(task).apply(task_project.task_tree)
        executor = MagicMock()
        executor.step = AsyncMock(return_value="drawing")

        result = await planner.plan_work(executor, task_project, MagicMock(), MagicMock())

        self.assertEqual(result.plan_diffs, [])
        self.assertIn("drawing", result.error)

    async def test_the_summary_is_written_once_every_task_is_closed(self):
        route = tasks.Task("route", "route", "worker", [], ["route"], tasks.TaskStatus.CLOSED)
        task_project = project.Project(goal="route the tray")
        task_project.task_tree.add_node(route)
        executor = MagicMock()
        executor.step = AsyncMock(return_value="the tray is routed")

        result = await planner.plan_work(executor, task_project, MagicMock(), MagicMock())

        self.assertEqual(result.summary, "the tray is routed")


if __name__ == "__main__":
    unittest.main()

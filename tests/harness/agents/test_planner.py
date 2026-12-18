import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import project
from harness import tasks
from harness.agents import planner


class PlanWorkTests(unittest.IsolatedAsyncioTestCase):

    async def test_a_new_task_goes_between_the_failed_task_and_the_one_before_it(self):
        draw = tasks.Task("draw", "worker", [], ["drawing"], tasks.TaskStatus.CLOSED, id="draw")
        route = tasks.Task("route", "worker", ["drawing"], ["route"], tasks.TaskStatus.FAILED, "no sizes", id="route")
        check = tasks.Task("check", "worker", ["route"], ["report"], id="check")
        task_project = project.Project(goal="route the tray")
        for task in (draw, route, check):
            task_project.task_tree.add_node(task)
        task_project.task_tree.connect_nodes(draw, route)
        task_project.task_tree.connect_nodes(route, check)
        is_file = AsyncMock()
        is_file.__name__ = "is_file"
        executor = MagicMock()
        executor.step = AsyncMock(return_value="size the tray\nCHECKS:\nis_file(path='sizes.csv')")

        await planner.plan_work(executor, task_project, [is_file], MagicMock(), MagicMock())

        size = task_project.task_tree.tasks[-1]
        await size.expected_outcomes[0]()
        is_file.assert_awaited_once_with(path="sizes.csv")
        self.assertEqual(size.description, "size the tray")
        self.assertEqual(size.prerequisites, draw.expected_outcomes)
        self.assertEqual(route.prerequisites, size.expected_outcomes)
        self.assertCountEqual(
            task_project.task_tree.edges, [("draw", size.id), (size.id, "route"), ("route", "check")]
        )
        self.assertEqual(route.status, tasks.TaskStatus.NEW)

    async def test_the_agent_is_told_what_is_wrong_with_its_task_and_answers_again(self):
        route = tasks.Task("route", "worker", [], ["route"], tasks.TaskStatus.FAILED, "no sizes", id="route")
        task_project = project.Project(goal="route the tray")
        task_project.task_tree.add_node(route)
        is_file = AsyncMock()
        is_file.__name__ = "is_file"
        executor = MagicMock()
        executor.step = AsyncMock(side_effect=["think about sizes", "size the tray\nCHECKS:\nis_file(path='sizes.csv')"])

        await planner.plan_work(executor, task_project, [is_file], MagicMock(), MagicMock())

        second_instruction = executor.step.await_args.kwargs["instruction"]
        self.assertIn("nothing checks the new task", second_instruction)
        self.assertEqual([task.description for task in task_project.task_tree.tasks], ["route", "size the tray"])

    async def test_the_summary_is_written_once_every_task_is_closed(self):
        route = tasks.Task("route", "worker", [], [], tasks.TaskStatus.CLOSED, id="route")
        task_project = project.Project(goal="route the tray")
        task_project.task_tree.add_node(route)
        executor = MagicMock()
        executor.step = AsyncMock(return_value="the tray is routed")

        result = await planner.plan_work(executor, task_project, [], MagicMock(), MagicMock())

        self.assertEqual(result.summary, "the tray is routed")


if __name__ == "__main__":
    unittest.main()

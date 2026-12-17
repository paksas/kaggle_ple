import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import project
from harness import tasks
from harness.agents import planner


class PlanEditorTests(unittest.IsolatedAsyncioTestCase):

    async def test_add_task_gives_a_diff_that_adds_the_task_to_the_project_tree(self):
        task_tree = tasks.TaskTree([])
        plan_editor = planner._PlanEditor(task_tree)

        task_id = await plan_editor.add_task(
            role="worker", description="read", prerequisites=[], expected_outcomes=["circuits"]
        )
        [add_diff] = plan_editor.diffs
        add_diff.apply(task_tree)

        added_task = task_tree.find_by_id(task_id)
        self.assertEqual(added_task.description, "read")

    async def test_check_finds_a_failed_task_left_as_it_is(self):
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=[], status=tasks.TaskStatus.FAILED,
        )
        task_tree = tasks.TaskTree([task_a])
        plan_editor = planner._PlanEditor(task_tree)

        errors = plan_editor.check()

        self.assertEqual(errors, ["task a failed: change it or delete it"])


class PlanWorkTests(unittest.IsolatedAsyncioTestCase):

    async def test_plan_work_does_not_ask_the_model_while_tasks_are_left(self):
        task_project = project.Project(goal="route the tray")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=[],
        )
        task_project.task_tree.add_node(task_a)
        executor = MagicMock()
        executor.step = AsyncMock()

        planner_result = await planner.plan_work(executor, task_project, MagicMock(), MagicMock())

        executor.step.assert_not_awaited()
        self.assertEqual(planner_result.plan_diffs, [])

    async def test_plan_work_returns_the_summary_once_every_task_is_closed(self):
        task_project = project.Project(goal="route the tray")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=[], status=tasks.TaskStatus.CLOSED,
        )
        task_project.task_tree.add_node(task_a)
        executor = MagicMock()
        executor.step = AsyncMock(return_value="the tray is routed")

        planner_result = await planner.plan_work(executor, task_project, MagicMock(), MagicMock())

        self.assertEqual(planner_result.summary, "the tray is routed")

    async def test_plan_work_asks_the_model_again_while_a_failed_task_is_left_as_it_is(self):
        task_project = project.Project(goal="route the tray")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=[], status=tasks.TaskStatus.FAILED,
        )
        task_project.task_tree.add_node(task_a)
        executor = MagicMock()
        executor.step = AsyncMock(side_effect=["nothing to change", "FAILED: the sheets are scanned"])

        planner_result = await planner.plan_work(executor, task_project, MagicMock(), MagicMock())

        self.assertEqual(planner_result.error, "FAILED: the sheets are scanned")


if __name__ == "__main__":
    unittest.main()

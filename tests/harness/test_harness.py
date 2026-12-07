import collections
import unittest
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

from harness import harness
from harness import project


class HarnessLoopTests(unittest.IsolatedAsyncioTestCase):

    async def test_worker_is_given_the_worker_tasks_oldest_first(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        worker_steps = agents["worker"].step.await_args_list
        worker_tasks = [worker_step.kwargs["task"] for worker_step in worker_steps]
        self.assertEqual(worker_tasks, ["first", "second"])

    async def test_every_worker_task_is_given_to_the_validator(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        validator_steps = agents["validator"].step.await_args_list
        validator_tasks = [validator_step.kwargs["task"] for validator_step in validator_steps]
        self.assertEqual(validator_tasks, ["first", "second"])

    async def test_planner_reviews_tasks_after_each_iteration(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        self.assertEqual(agents["planner"].step.await_count, 4)

    async def test_cleaner_runs_once_in_each_iteration(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        self.assertEqual(agents["cleaner"].step.await_count, 3)


if __name__ == "__main__":
    unittest.main()

import collections
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

from harness import harness
from harness import project


class HarnessLoopTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # The loop writes its logs and the project under the folder the harness works in.
        self._folder_before = os.getcwd()
        self._working_folder = tempfile.TemporaryDirectory()
        os.chdir(self._working_folder.name)

    def tearDown(self):
        os.chdir(self._folder_before)
        self._working_folder.cleanup()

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

    async def test_worker_and_validator_log_by_the_task_and_its_iteration(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")
        tasks = await task_project.tasks()
        first_id = tasks[0].id
        second_id = tasks[1].id

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
            patch.object(harness.logger, "new_task_logger") as new_task_logger,
        ):
            await harness.agent_loop(session)

        task_loggers = [made.kwargs for made in new_task_logger.call_args_list]
        self.assertEqual(
            task_loggers,
            [
                {"name": "worker", "iteration_index": 1, "task_id": first_id},
                {"name": "validator", "iteration_index": 1, "task_id": first_id},
                {"name": "worker", "iteration_index": 2, "task_id": second_id},
                {"name": "validator", "iteration_index": 2, "task_id": second_id},
            ],
        )

    async def test_planner_and_cleaner_log_by_the_iteration(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
            patch.object(harness.logger, "new_iteration_logger") as new_iteration_logger,
        ):
            await harness.agent_loop(session)

        iteration_loggers = [made.kwargs for made in new_iteration_logger.call_args_list]
        self.assertEqual(
            iteration_loggers,
            [
                {"name": "planner", "iteration_index": 0},
                {"name": "cleaner", "iteration_index": 1},
                {"name": "planner", "iteration_index": 1},
                {"name": "cleaner", "iteration_index": 2},
                {"name": "planner", "iteration_index": 2},
            ],
        )


if __name__ == "__main__":
    unittest.main()

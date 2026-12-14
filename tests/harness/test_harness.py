import collections
import os
import pathlib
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
        harness.logger.set_log_folder(None)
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
        await task_project.add_task(role="worker", description="second")
        await task_project.add_task(role="worker", description="third")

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
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")
        await task_project.add_task(role="worker", description="third")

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

    async def test_with_a_log_folder_agents_log_by_iteration_and_worker_tasks_by_task(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        tasks = await task_project.tasks()
        first_id = tasks[0].id

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, True, True])
        harness.logger.set_log_folder("roof-deck-design")

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        runs_folder = pathlib.Path("runs")
        log_paths = runs_folder.rglob("*.log")
        written_logs = [str(log_path) for log_path in log_paths]
        written_logs.sort()
        project_folder = pathlib.Path("runs/roof-deck-design/project")
        self.assertEqual(
            written_logs,
            [
                "runs/roof-deck-design/iter_0/planner.log",
                "runs/roof-deck-design/iter_1/cleaner.log",
                "runs/roof-deck-design/iter_1/planner.log",
                f"runs/roof-deck-design/task_{first_id}/validator.log",
                f"runs/roof-deck-design/task_{first_id}/worker.log",
            ],
        )
        self.assertTrue(project_folder.is_dir())

    async def test_without_a_log_folder_nothing_is_written(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        is_loop_finished = PropertyMock(side_effect=[False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        working_folder = pathlib.Path(".")
        written_paths = working_folder.iterdir()
        written = list(written_paths)
        self.assertEqual(written, [])


if __name__ == "__main__":
    unittest.main()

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

    async def test_worker_is_given_the_parts_of_a_task_before_the_task_after_it(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")
        tasks = await task_project.tasks()
        await task_project.add_task(role="worker", description="part of first", parent_id=tasks[0].id)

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
        self.assertEqual(worker_tasks, ["part of first", "second"])

    async def test_task_the_validator_passed_is_closed(self):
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

        tasks = await task_project.tasks()
        self.assertEqual(tasks[0].status, project.TaskStatus.CLOSED)

    async def test_task_closes_once_all_its_parts_are_closed(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        tasks = await task_project.tasks()
        await task_project.add_task(role="worker", description="part of first", parent_id=tasks[0].id)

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

        tasks = await task_project.tasks()
        self.assertEqual(tasks[0].status, project.TaskStatus.CLOSED)

    async def test_validator_does_not_check_a_task_the_worker_failed(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        worker_fails = task_project.fail_task(reason="no drawings")
        agents["worker"].step = MagicMock(return_value=worker_fails)
        is_loop_finished = PropertyMock(side_effect=[False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        self.assertEqual(agents["validator"].step.await_count, 0)

    async def test_new_tasks_beside_a_failed_task_are_deleted(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        worker_fails = task_project.fail_task(reason="no drawings")
        agents["worker"].step = MagicMock(return_value=worker_fails)
        is_loop_finished = PropertyMock(side_effect=[False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        tasks = await task_project.tasks()
        descriptions = [task.description for task in tasks]
        self.assertEqual(descriptions, ["first"])

    async def test_planner_replans_the_task_whose_part_failed(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        tasks = await task_project.tasks()
        first_id = tasks[0].id
        await task_project.add_task(role="worker", description="part of first", parent_id=first_id)

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        worker_fails = task_project.fail_task(reason="no drawings")
        agents["worker"].step = MagicMock(return_value=worker_fails)
        is_loop_finished = PropertyMock(side_effect=[False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        planner_steps = agents["planner"].step.await_args_list
        first_planner_task = planner_steps[0].kwargs["task"]
        self.assertIn(first_id, first_planner_task)

    async def test_task_the_planner_added_nothing_to_after_its_part_failed_fails_too(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        tasks = await task_project.tasks()
        await task_project.add_task(role="worker", description="part of first", parent_id=tasks[0].id)

        session = MagicMock()
        session.time_left.return_value = None
        agents = collections.defaultdict(AsyncMock)
        worker_fails = task_project.fail_task(reason="no drawings")
        agents["worker"].step = MagicMock(return_value=worker_fails)
        is_loop_finished = PropertyMock(side_effect=[False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        tasks = await task_project.tasks()
        self.assertEqual(tasks[0].status, project.TaskStatus.FAILED)
        self.assertEqual(agents["planner"].step.await_count, 2)

    async def test_planner_does_not_run_while_its_plan_has_tasks_left(self):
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

        self.assertEqual(agents["planner"].step.await_count, 0)

    async def test_planner_writes_the_summary_once_no_task_is_left(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")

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

        planner_task = agents["planner"].step.await_args.kwargs["task"]
        self.assertEqual(planner_task, harness.prompts.WRITE_SUMMARY)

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

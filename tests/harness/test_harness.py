import collections
import unittest
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

from harness import agent
from harness import harness
from harness import project
from harness.models import claude


class HarnessLoopTests(unittest.IsolatedAsyncioTestCase):

    async def test_every_worker_task_is_assigned_to_a_validator(self):
        task_project = project.Project(goal="route the tray", roles=harness.ROLES)
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")

        session = MagicMock()
        session.time_left.return_value = None
        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)
        worker = agent.Agent(role="worker", instruction="work", agent_tools=[], model=model)
        validator = AsyncMock()
        agents = collections.defaultdict(AsyncMock, worker=worker, validator=validator)
        is_loop_finished = PropertyMock(side_effect=[False, False, True, True])

        with (
            patch.object(project.Project, "finished", is_loop_finished),
            patch.object(harness.project, "Project", return_value=task_project),
            patch.object(harness, "new_agents", return_value=agents),
        ):
            await harness.agent_loop(session)

        open_tasks = await task_project.tasks()
        validator_tasks = [task.description for task in open_tasks if task.assignee == "validator"]
        self.assertEqual(validator_tasks, ["first", "second"])
        self.assertEqual(validator.step.await_count, 2)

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

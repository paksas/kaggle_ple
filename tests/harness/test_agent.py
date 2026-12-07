import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import agent
from harness import project
from harness.models import claude


class AgentStepTests(unittest.IsolatedAsyncioTestCase):

    async def test_agent_takes_first_task_assigned_to_it(self):
        task_project = project.Project(goal="route the tray", roles=["worker", "validator"])
        await task_project.add_task(role="validator", description="validate")
        await task_project.add_task(role="worker", description="first")
        await task_project.add_task(role="worker", description="second")

        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)

        worker = agent.Agent(role="worker", instruction="work", agent_tools=[], model=model)
        await worker.step(proj=task_project, timer=MagicMock())

        open_tasks = await task_project.tasks()
        open_descriptions = [open_task.description for open_task in open_tasks]
        self.assertEqual(open_descriptions, ["validate", "second"])

    async def test_agent_logs_progress_to_scratchpad(self):
        task_project = project.Project(goal="route the tray", roles=["worker"])
        await task_project.add_task(role="worker", description="first")

        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)

        worker = agent.Agent(role="worker", instruction="work", agent_tools=[], model=model)
        await worker.step(proj=task_project, timer=MagicMock())

        scratchpad = await task_project.scratchpad()

        self.assertIn("done", scratchpad)


if __name__ == "__main__":
    unittest.main()

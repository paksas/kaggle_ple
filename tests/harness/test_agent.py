import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import agent
from harness import project
from harness.models import claude


class AgentStepTests(unittest.IsolatedAsyncioTestCase):

    async def test_agent_is_briefed_with_the_task_it_is_given(self):
        task_project = project.Project(goal="route the tray")

        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)

        executor = agent.AgentExecutor(model=model)
        await executor.step(
            role="worker",
            instruction="work",
            agent_tools=[],
            task="first",
            proj=task_project,
            timer=MagicMock(),
            log=MagicMock(),
        )

        prompt = model.complete.await_args.args[0]
        self.assertIn("Your task:\nfirst", prompt)

    async def test_agent_logs_progress_to_scratchpad(self):
        task_project = project.Project(goal="route the tray")

        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)

        executor = agent.AgentExecutor(model=model)
        await executor.step(
            role="worker",
            instruction="work",
            agent_tools=[],
            task="first",
            proj=task_project,
            timer=MagicMock(),
            log=MagicMock(),
        )

        scratchpad = await task_project.scratchpad()

        self.assertIn("done", scratchpad)


if __name__ == "__main__":
    unittest.main()

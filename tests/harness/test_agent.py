import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import agent
from harness.models import claude


class AgentStepTests(unittest.IsolatedAsyncioTestCase):

    async def test_agent_is_briefed_with_the_instruction_it_is_given(self):
        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)

        executor = agent.AgentExecutor(model=model)
        await executor.step(
            instruction="route the tray",
            agent_tools=[],
            timer=MagicMock(),
            log=MagicMock(),
        )

        prompt = model.complete.await_args.args[0]
        self.assertEqual(prompt, "route the tray")

    async def test_agent_returns_the_models_reply(self):
        model = AsyncMock()
        model.complete.return_value = claude.CompletionResponse("done", [], None)

        executor = agent.AgentExecutor(model=model)
        reply = await executor.step(
            instruction="route the tray",
            agent_tools=[],
            timer=MagicMock(),
            log=MagicMock(),
        )

        self.assertEqual(reply, "done")


if __name__ == "__main__":
    unittest.main()

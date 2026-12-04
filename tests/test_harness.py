import asyncio
import functools
from typing import Awaitable
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from eval import taskbridge
from harness import harness
from harness.models import claude


class SolveLoopTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.model = patch.object(harness, "CLAUDE").start()
        self.model.complete = AsyncMock()
        self.socket = MagicMock()
        self.socket.send = AsyncMock()

    def tearDown(self):
        patch.stopall()

    async def test_stops_when_the_model_calls_no_tool(self):
        task = {"instruction": "Add 2 and 2.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("The answer is 4.", [], usage)
        never_asked_for = claude.CompletionResponse("Something else.", [], usage)
        self.model.complete.side_effect = [answer, never_asked_for]

        final_message = await harness.solve(session)

        self.assertEqual(self.model.complete.await_count, 1)
        self.assertEqual(final_message, "The answer is 4.")

    async def test_runs_on_an_untimed_task(self):
        task = {"instruction": "Add 2 and 2.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        tool = lambda: asyncio.sleep(0, "tool result")
        first_tool_call: functools.partial[Awaitable[str]] = functools.partial(tool)
        second_tool_call: functools.partial[Awaitable[str]] = functools.partial(tool)
        working = claude.CompletionResponse("Working.", [first_tool_call], usage)
        still_working = claude.CompletionResponse("Still working.", [second_tool_call], usage)
        answer = claude.CompletionResponse("Done.", [], usage)
        self.model.complete.side_effect = [working, still_working, answer]

        final_message = await harness.solve(session)

        self.assertEqual(self.model.complete.await_count, 3)
        self.assertEqual(final_message, "Done.")

    async def test_runs_while_the_model_calls_tools(self):
        task = {"instruction": "Add 2 and 2.", "workdir": "/app", "limits": {"agent_timeout_sec": 3600}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        tool = lambda: asyncio.sleep(0, "tool result")
        first_tool_call: functools.partial[Awaitable[str]] = functools.partial(tool)
        second_tool_call: functools.partial[Awaitable[str]] = functools.partial(tool)
        working = claude.CompletionResponse("Working.", [first_tool_call], usage)
        still_working = claude.CompletionResponse("Still working.", [second_tool_call], usage)
        answer = claude.CompletionResponse("Done.", [], usage)
        self.model.complete.side_effect = [working, still_working, answer]

        final_message = await harness.solve(session)

        self.assertEqual(self.model.complete.await_count, 3)
        self.assertEqual(final_message, "Done.")

    async def test_stops_when_the_time_runs_out(self):
        task = {"instruction": "Add 2 and 2.", "workdir": "/app", "limits": {"agent_timeout_sec": 3600}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        patch.object(session, "time_left", side_effect=[3600.0, 10.0]).start()
        tool = lambda: asyncio.sleep(0, "tool result")
        tool_call: functools.partial[Awaitable[str]] = functools.partial(tool)
        working = claude.CompletionResponse("Working.", [tool_call], usage)
        never_asked_for = claude.CompletionResponse("Done.", [], usage)
        self.model.complete.side_effect = [working, never_asked_for]

        final_message = await harness.solve(session)

        self.assertEqual(self.model.complete.await_count, 1)
        self.assertIsNone(final_message)

    async def test_does_not_start_without_time_for_a_summary(self):
        too_little_time = harness.SECONDS_FOR_FINAL_SUMMARY_CALL - 1
        task = {"instruction": "Add 2 and 2.", "workdir": "/app", "limits": {"agent_timeout_sec": too_little_time}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        never_asked_for = claude.CompletionResponse("Done.", [], usage)
        self.model.complete.side_effect = [never_asked_for]

        final_message = await harness.solve(session)

        self.assertEqual(self.model.complete.await_count, 0)
        self.assertIsNone(final_message)


if __name__ == "__main__":
    unittest.main()

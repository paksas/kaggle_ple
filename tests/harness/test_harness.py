import functools
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from eval import taskbridge
from harness import harness
from harness import prompts
from harness.models import claude


class SolveLoopTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.model = patch.object(harness, "CLAUDE").start()
        self.model.complete = AsyncMock()
        self.socket = MagicMock()
        self.socket.send = AsyncMock()

    def tearDown(self):
        patch.stopall()

    async def test_the_planner_starts_with_the_review_task_and_the_sessions_instruction_as_the_goal(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {"agent_timeout_sec": 3600}}
        session = taskbridge.Session(self.socket, task)
        patch.object(session, "time_left", side_effect=[3600.0, 3600.0, 10.0]).start()
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("There is nothing to plan.", [], usage)
        self.model.complete.side_effect = [answer]

        await harness.solve(session)

        first_prompt = self.model.complete.await_args_list[0].args[0]
        self.assertEqual(
            first_prompt,
            prompts.PLANNER + "\n"
            "\n"
            "The goal:\n"
            "Route the cable tray.\n"
            "\n"
            "The scratchpad:\n"
            "\n"
            "\n"
            "Your task:\n" + prompts.REVIEW_TASK,
        )

    async def test_returns_the_summary_the_project_was_finished_with(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        prompts_seen = []

        async def complete(prompt: str, offered_tools: list) -> claude.CompletionResponse:
            prompts_seen.append(prompt)
            if len(prompts_seen) > 1:
                answer = claude.CompletionResponse("Finished.", [], usage)
                return answer
            tools_by_name = {tool.__name__: tool for tool in offered_tools}
            finish = tools_by_name["finish"]
            tool_call = functools.partial(finish, summary="The model is at output/model.ifc.")
            working = claude.CompletionResponse("Everything is in place.", [tool_call], usage)
            return working

        self.model.complete = complete

        final_message = await harness.solve(session)

        model_calls = len(prompts_seen)
        self.assertEqual(final_message, "The model is at output/model.ifc.")
        self.assertEqual(model_calls, 2)

    async def test_a_task_the_planner_adds_for_the_worker_is_the_workers_next_task(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        prompts_seen = []

        async def complete(prompt: str, offered_tools: list) -> claude.CompletionResponse:
            prompts_seen.append(prompt)
            tools_by_name = {tool.__name__: tool for tool in offered_tools}
            turn = len(prompts_seen)
            if turn == 1:  # the planner plans
                add_task = tools_by_name["add_task"]
                tool_call = functools.partial(add_task, role="worker", description="Read the drawing sheets.")
                planning = claude.CompletionResponse("Planning.", [tool_call], usage)
                return planning
            if turn == 4:  # the planner reviews
                finish = tools_by_name["finish"]
                tool_call = functools.partial(finish, summary="The sheets are read.")
                finishing = claude.CompletionResponse("Nothing is missing.", [tool_call], usage)
                return finishing
            answer = claude.CompletionResponse("Done.", [], usage)
            return answer

        self.model.complete = complete

        final_message = await harness.solve(session)

        model_calls = len(prompts_seen)
        workers_prompt = prompts_seen[2]
        starts_with_the_workers_instruction = workers_prompt.startswith(prompts.WORKER)
        ends_with_the_planners_task = workers_prompt.endswith("Your task:\nRead the drawing sheets.")
        self.assertTrue(starts_with_the_workers_instruction)
        self.assertTrue(ends_with_the_planners_task)
        self.assertEqual(model_calls, 5)
        self.assertEqual(final_message, "The sheets are read.")

    async def test_returns_the_scratchpad_when_the_time_runs_out(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {"agent_timeout_sec": 3600}}
        session = taskbridge.Session(self.socket, task)
        patch.object(session, "time_left", side_effect=[3600.0, 3600.0, 10.0]).start()
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("The worker has to read the sheets first.", [], usage)
        self.model.complete.side_effect = [answer]

        final_message = await harness.solve(session)

        self.assertEqual(
            final_message,
            "[planner] " + prompts.REVIEW_TASK + "\nThe worker has to read the sheets first.",
        )

    async def test_does_not_start_without_time_for_a_summary(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {"agent_timeout_sec": 10}}
        session = taskbridge.Session(self.socket, task)
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        never_asked_for = claude.CompletionResponse("Done.", [], usage)
        self.model.complete.side_effect = [never_asked_for]

        final_message = await harness.solve(session)

        self.assertEqual(self.model.complete.await_count, 0)
        self.assertEqual(final_message, "")


if __name__ == "__main__":
    unittest.main()

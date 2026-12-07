import functools
from typing import Awaitable
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from eval import taskbridge
from harness import agent
from harness import project
from harness import session_timer
from harness.models import claude


class AgentStepTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.socket = MagicMock()
        self.socket.send = AsyncMock()

    def tearDown(self):
        patch.stopall()

    async def test_does_nothing_without_a_task_addressed_to_its_role(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="validator", description="Check the tray route.")
        model = MagicMock()
        model.complete = AsyncMock()
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[], model=model)

        await worker.step(project=task_project, timer=timer)

        open_tasks = task_project.open_tasks()
        self.assertEqual(model.complete.await_count, 0)
        self.assertEqual(open_tasks, "0. [validator] Check the tray route.")

    async def test_takes_the_oldest_task_addressed_to_its_role(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="validator", description="Check the tray route.")
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="worker", description="Route the cable tray.")
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("The sheets are read.", [], usage)
        model = MagicMock()
        model.complete = AsyncMock(side_effect=[answer])
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[], model=model)

        await worker.step(project=task_project, timer=timer)

        open_tasks = task_project.open_tasks()
        self.assertEqual(open_tasks, "0. [validator] Check the tray route.\n1. [worker] Route the cable tray.")

    async def test_starts_with_its_instruction_the_goal_the_scratchpad_and_its_task(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.append_note("Rows run east to west.")
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="validator", description="Check the tray route.")
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("The sheets are read.", [], usage)
        model = MagicMock()
        model.complete = AsyncMock(side_effect=[answer])
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[], model=model)

        await worker.step(project=task_project, timer=timer)

        first_prompt = model.complete.await_args_list[0].args[0]
        self.assertEqual(
            first_prompt,
            "You are the worker.\n"
            "\n"
            "The goal:\n"
            "Route the cable tray.\n"
            "\n"
            "The scratchpad:\n"
            "Rows run east to west.\n"
            "\n"
            "Your task:\n"
            "Read the drawing sheets.",
        )

    async def test_offers_the_model_its_own_tools_and_the_project_tools(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        async def measure(row: str) -> str:
            """Measure a row."""
            return "12 m"

        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("The sheets are read.", [], usage)
        model = MagicMock()
        model.complete = AsyncMock(side_effect=[answer])
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[measure], model=model)

        await worker.step(project=task_project, timer=timer)

        offered_tools = model.complete.await_args_list[0].args[1]
        offered_names = [tool.__name__ for tool in offered_tools]
        self.assertEqual(offered_names, ["measure", "scratchpad", "append_note", "add_task", "del_task", "finish"])

    async def test_puts_each_tool_call_and_what_it_returned_into_the_next_prompt(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        async def measure(row: str) -> str:
            """Measure a row."""
            return "12 m"

        tool_call: functools.partial[Awaitable[str]] = functools.partial(measure, row="A")
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        working = claude.CompletionResponse("Measuring row A.", [tool_call], usage)
        answer = claude.CompletionResponse("Row A is 12 m long.", [], usage)
        model = MagicMock()
        model.complete = AsyncMock(side_effect=[working, answer])
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[measure], model=model)

        await worker.step(project=task_project, timer=timer)

        first_prompt = model.complete.await_args_list[0].args[0]
        second_prompt = model.complete.await_args_list[1].args[0]
        self.assertEqual(second_prompt, first_prompt + "\n\nMeasuring row A.\n\nmeasure(row='A')\n\n12 m")

    async def test_the_reply_without_a_tool_call_ends_the_step_and_goes_to_the_scratchpad(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        answer = claude.CompletionResponse("The sheets are read.", [], usage)
        never_asked_for = claude.CompletionResponse("Something else.", [], usage)
        model = MagicMock()
        model.complete = AsyncMock(side_effect=[answer, never_asked_for])
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[], model=model)

        await worker.step(project=task_project, timer=timer)

        scratchpad = await task_project.scratchpad()
        self.assertEqual(model.complete.await_count, 1)
        self.assertEqual(scratchpad, "[worker] Read the drawing sheets.\nThe sheets are read.")

    async def test_a_task_the_model_adds_reaches_the_project(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {}}
        session = taskbridge.Session(self.socket, task)
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="worker", description="Route the cable tray.")
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        prompts_seen = []

        async def complete(prompt: str, offered_tools: list) -> claude.CompletionResponse:
            prompts_seen.append(prompt)
            if len(prompts_seen) > 1:
                answer = claude.CompletionResponse("The tray is routed.", [], usage)
                return answer
            tools_by_name = {tool.__name__: tool for tool in offered_tools}
            add_task = tools_by_name["add_task"]
            tool_call = functools.partial(add_task, role="validator", description="Check the tray route.")
            working = claude.CompletionResponse("Handing over.", [tool_call], usage)
            return working

        model = MagicMock()
        model.complete = complete
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[], model=model)

        await worker.step(project=task_project, timer=timer)

        open_tasks = task_project.open_tasks()
        self.assertEqual(open_tasks, "0. [validator] Check the tray route.")

    async def test_stops_when_the_time_runs_out(self):
        task = {"instruction": "Route the cable tray.", "workdir": "/app", "limits": {"agent_timeout_sec": 3600}}
        session = taskbridge.Session(self.socket, task)
        patch.object(session, "time_left", side_effect=[3600.0, 10.0]).start()
        timer = session_timer.Timer(session=session, final_summary_seconds=20)
        task_project = project.Project(goal="Route the cable tray.", roles=["worker", "validator"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        async def measure(row: str) -> str:
            """Measure a row."""
            return "12 m"

        tool_call: functools.partial[Awaitable[str]] = functools.partial(measure, row="A")
        usage = claude.Usage(input_tokens=10, output_tokens=5, cache_read_tokens=0)
        working = claude.CompletionResponse("Measuring row A.", [tool_call], usage)
        never_asked_for = claude.CompletionResponse("Row A is 12 m long.", [], usage)
        model = MagicMock()
        model.complete = AsyncMock(side_effect=[working, never_asked_for])
        worker = agent.Agent(role="worker", instruction="You are the worker.", tools=[measure], model=model)

        await worker.step(project=task_project, timer=timer)

        scratchpad = await task_project.scratchpad()
        self.assertEqual(model.complete.await_count, 1)
        self.assertEqual(scratchpad, "")


if __name__ == "__main__":
    unittest.main()

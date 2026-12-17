import dataclasses
import logging
from typing import Awaitable, Callable

from harness import agent
from harness import project
from harness import session_timer
from harness import tasks
from harness import tools

WORKER = "worker"

_FAILED = "FAILED:"

_INSTRUCTION = """\
Your role is worker. You do the task you are given, and nothing else.
- Read `scratchpad` first if your task builds on earlier work: it holds what the other \
agents reported.
- Write each deliverable exactly where and in the format the goal asks, then run or \
reopen it to check it.
- Do not add or delete tasks and do not call `finish`: the planner manages the task list.
- Reply with what you did, where the results are, and how they can be checked.
- If you cannot do the task, start your reply with `FAILED:` and the reason.
"""

# What the agent's turn starts with.
_BRIEFING = """\
{instruction}

The goal:
{goal}

Your task:
{task}"""


@dataclasses.dataclass(frozen=True)
class WorkerResult:
    report: str
    error: str = ""


def _agent_tools(
    task_project: project.Project, task_tools: list[Callable[..., Awaitable[str]]]
) -> list[Callable[..., Awaitable[str]]]:
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    append_note = tools.async_method_as_tool(task_project.append_note)
    open_file = tools.async_method_as_tool(task_project.open_file)
    del_file = tools.async_method_as_tool(task_project.del_file)
    worker_tools = task_tools + [read_scratchpad, append_note, open_file, del_file]
    return worker_tools


async def do_work(
    executor: agent.AgentExecutor,
    task: tasks.Task,
    task_project: project.Project,
    task_tools: list[Callable[..., Awaitable[str]]],
    timer: session_timer.Timer,
    log: logging.Logger,
) -> WorkerResult:
    """Has the worker do the task."""
    worker_tools = _agent_tools(task_project, task_tools)
    briefing = _BRIEFING.format(instruction=_INSTRUCTION, goal=task_project.goal, task=task.description)
    reply = await executor.step(
        instruction=briefing,
        agent_tools=worker_tools,
        timer=timer,
        log=log,
    )

    await task_project.append_note(f"[{WORKER}] {task.description}\n{reply}")

    is_failed = reply.lstrip().startswith(_FAILED)
    error = reply if is_failed else ""
    return WorkerResult(report=reply, error=error)


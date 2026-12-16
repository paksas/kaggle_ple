import logging
from typing import Awaitable, Callable

from harness import agent
from harness import project
from harness import session_timer
from harness import tools

WORKER = "worker"

_INSTRUCTION = """\
Your role is worker. You do the task you are given, and nothing else.
- Read `scratchpad` first if your task builds on earlier work: it holds what the other \
agents reported.
- Write each deliverable exactly where and in the format the goal asks, then run or \
reopen it to check it.
- Do not add or delete tasks and do not call `finish`: the planner manages the task list.
- Reply with what you did, where the results are, and how they can be checked.
- If you cannot do the task, call `fail_task` with the reason.
"""


def _agent_tools(
    task_project: project.Project, task_tools: list[Callable[..., Awaitable[str]]]
) -> list[Callable[..., Awaitable[str]]]:
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    append_note = tools.async_method_as_tool(task_project.append_note)
    open_file = tools.async_method_as_tool(task_project.open_file)
    del_file = tools.async_method_as_tool(task_project.del_file)
    fail_task = tools.async_method_as_tool(task_project.fail_task)
    worker_tools = task_tools + [read_scratchpad, append_note, open_file, del_file, fail_task]
    return worker_tools


async def work(
    executor: agent.AgentExecutor,
    task: project.Task,
    task_project: project.Project,
    task_tools: list[Callable[..., Awaitable[str]]],
    timer: session_timer.Timer,
    log: logging.Logger,
) -> None:
    """Has the worker do the task."""
    worker_tools = _agent_tools(task_project, task_tools)
    await executor.step(
        role=WORKER,
        instruction=_INSTRUCTION,
        agent_tools=worker_tools,
        task=task.description,
        proj=task_project,
        timer=timer,
        log=log,
    )

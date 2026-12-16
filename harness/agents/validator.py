import logging
from typing import Awaitable, Callable

from harness import agent
from harness import project
from harness import session_timer
from harness import tools

VALIDATOR = "validator"

_INSTRUCTION = """\
Your role is validator. Your task is the one the worker has just finished: check the \
worker's result against the task and the goal. You do not change the work.
- Check that each of the task's prerequisites was there for the worker to use.
- Check that each of the task's expected outcomes exists and is what it says.
- Take the checks from the task's and the goal's own words: the files that must exist, \
their format, every constraint and every number.
- Run each check yourself in the container. Do not rely on what the scratchpad claims.
- Do not add or delete tasks and do not call `finish`: the planner manages the task list.
- Reply with the verdict: what you checked, what passed, and for each check that failed \
exactly what is wrong and how you found it.
- If a check failed, call `fail_task` with what is wrong.
"""

_VALIDATE_TASK = """\
{description}

Its prerequisites:
{prerequisites}

Its expected outcomes:
{expected_outcomes}"""


def _agent_tools(
    task_project: project.Project, task_tools: list[Callable[..., Awaitable[str]]]
) -> list[Callable[..., Awaitable[str]]]:
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    append_note = tools.async_method_as_tool(task_project.append_note)
    open_file = tools.async_method_as_tool(task_project.open_file)
    del_file = tools.async_method_as_tool(task_project.del_file)
    fail_task = tools.async_method_as_tool(task_project.fail_task)
    validator_tools = task_tools + [read_scratchpad, append_note, open_file, del_file, fail_task]
    return validator_tools


async def validate(
    executor: agent.AgentExecutor,
    task: project.Task,
    task_project: project.Project,
    task_tools: list[Callable[..., Awaitable[str]]],
    timer: session_timer.Timer,
    log: logging.Logger,
) -> None:
    """Has the validator check the work on the task against its prerequisites and expected outcomes."""
    prerequisite_lines = [f"- {prerequisite}" for prerequisite in task.prerequisites]
    outcome_lines = [f"- {outcome}" for outcome in task.expected_outcomes]
    prerequisites = "\n".join(prerequisite_lines)
    expected_outcomes = "\n".join(outcome_lines)
    validation = _VALIDATE_TASK.format(
        description=task.description, prerequisites=prerequisites, expected_outcomes=expected_outcomes
    )
    validator_tools = _agent_tools(task_project, task_tools)
    await executor.step(
        role=VALIDATOR,
        instruction=_INSTRUCTION,
        agent_tools=validator_tools,
        task=validation,
        proj=task_project,
        timer=timer,
        log=log,
    )

import dataclasses
import logging
from typing import Awaitable, Callable

from harness import agent
from harness import project
from harness import session_timer
from harness import tasks
from harness import tools

VALIDATOR = "validator"

_FAILED = "FAILED:"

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
- If a check failed, start your reply with `FAILED:`.
"""

# What the agent's turn starts with.
_BRIEFING = """\
{instruction}

The goal:
{goal}

Your task:
{task}"""

_VALIDATE_TASK = """\
{description}

Its prerequisites:
{prerequisites}

Its expected outcomes:
{expected_outcomes}

The worker reported:
{report}"""


@dataclasses.dataclass(frozen=True)
class ValidatorResult:
    error: str = ""


def _agent_tools(
    task_project: project.Project, task_tools: list[Callable[..., Awaitable[str]]]
) -> list[Callable[..., Awaitable[str]]]:
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    append_note = tools.async_method_as_tool(task_project.append_note)
    open_file = tools.async_method_as_tool(task_project.open_file)
    del_file = tools.async_method_as_tool(task_project.del_file)
    validator_tools = task_tools + [read_scratchpad, append_note, open_file, del_file]
    return validator_tools


async def check_work(
    executor: agent.AgentExecutor,
    task: tasks.Task,
    worker_result_summary: str,
    task_project: project.Project,
    task_tools: list[Callable[..., Awaitable[str]]],
    timer: session_timer.Timer,
    log: logging.Logger,
) -> ValidatorResult:
    """Has the validator check the work on the task against its prerequisites and expected outcomes."""
    prerequisite_lines = [f"- {prerequisite}" for prerequisite in task.prerequisites]
    outcome_lines = [f"- {outcome}" for outcome in task.expected_outcomes]
    prerequisites = "\n".join(prerequisite_lines)
    expected_outcomes = "\n".join(outcome_lines)
    validation = _VALIDATE_TASK.format(
        description=task.description,
        prerequisites=prerequisites,
        expected_outcomes=expected_outcomes,
        report=worker_result_summary,
    )
    validator_tools = _agent_tools(task_project, task_tools)
    briefing = _BRIEFING.format(instruction=_INSTRUCTION, goal=task_project.goal, task=validation)
    reply = await executor.step(
        instruction=briefing,
        agent_tools=validator_tools,
        timer=timer,
        log=log,
    )

    await task_project.append_note(f"[{VALIDATOR}] {validation}\n{reply}")

    is_failed = reply.lstrip().startswith(_FAILED)
    error = reply if is_failed else ""
    return ValidatorResult(error=error)

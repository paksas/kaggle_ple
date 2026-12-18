import dataclasses
import inspect
import logging
from typing import Awaitable, Callable

from harness import agent
from harness import project
from harness import session_timer
from harness import tasks
from harness import tools

# Stands in the reply between the description of the new task and the calls that check it.
_CHECKS = "CHECKS:"

_MAX_FAILED_ATTEMPTS = 5

_NEW_NODE = """\
The goal:
{goal}

Done so far:
{done}

This was tried next, and it failed:
{failed}

Why it failed:
{failure}

What one thing has to be done in between, so that it can succeed? Reply with the \
description of that task, naming each file it has to make, then with the calls that check it once \
it is done, one on each line:

what to do
CHECKS:
is_file(path='/folder/file.csv')

These can be called:
{checks}"""

# Added to why the task failed.
_REFUSED = """

This was then planned to be done in between:
{reply}

That plan was refused: {errors}"""

_SUMMARY = """\
The goal:
{goal}

Every task is done:
{tree}

Reply with the final message: each deliverable, where it is, and the key results."""


@dataclasses.dataclass(frozen=True)
class PlannerResult:
    summary: str = ""
    error: str = ""


def _insert_task(
    tree: tasks.TaskTree,
    tasks_before: list[tasks.Task],
    failed_task: tasks.Task,
    reply: str,
    check_tools: list[Callable[..., Awaitable[str | None]]],
) -> list[str]:
    """Puts the task in the reply before the failed one; returns what is wrong with it, and then the tree is as it was."""
    description, _, calls_text = reply.partition(_CHECKS)
    try:
        outcomes = [tools.str_to_tool_call(line, check_tools) for line in calls_text.strip().splitlines()]
    except (KeyError, SyntaxError, TypeError, ValueError) as error:
        return [f"a check cannot be called: {error!r}"]
    if not outcomes:
        return ["nothing checks the new task"]

    # The new task needs what the failed one needed, and the failed one now needs the new task.
    new_task = tasks.Task(
        description=description.strip(),
        assignee=failed_task.assignee,
        prerequisites=failed_task.prerequisites,
        expected_outcomes=outcomes,
    )
    failed_task.prerequisites = outcomes
    tree.add_node(new_task)
    for task_before in tasks_before:
        tree.disconnect_nodes(task_before, failed_task)
        tree.connect_nodes(task_before, new_task)
    tree.connect_nodes(new_task, failed_task)

    errors = tree.check()
    if errors:
        tree.del_node(new_task.id)
        failed_task.prerequisites = new_task.prerequisites
        for task_before in tasks_before:
            tree.connect_nodes(task_before, failed_task)
    return errors


async def plan_work(
    executor: agent.AgentExecutor,
    task_project: project.Project,
    check_tools: list[Callable[..., Awaitable[str | None]]],
    timer: session_timer.Timer,
    log: logging.Logger,
) -> PlannerResult:
    """Puts a new task before each failed one; once every task is closed, writes the summary."""
    tree = task_project.task_tree
    if all(task.status == tasks.TaskStatus.CLOSED for task in tree.tasks):
        tree_text = tree.serialize()
        instruction = _SUMMARY.format(goal=task_project.goal, tree=tree_text)
        summary = await executor.step(instruction=instruction, agent_tools=[], timer=timer, log=log)
        return PlannerResult(summary=summary)

    checks = "\n".join(f"{tool.__name__}{inspect.signature(tool)}" for tool in check_tools)
    failed_attempts = 0
    while failed_tasks := [task for task in tree.tasks if task.status == tasks.TaskStatus.FAILED]:
        failed_task = failed_tasks[0]
        tasks_before = [task for task in tree.tasks if (task.id, failed_task.id) in tree.edges]
        done = "\n\n".join(task.description for task in tasks_before) or "nothing yet"
        instruction = _NEW_NODE.format(
            goal=task_project.goal,
            done=done,
            failed=failed_task.description,
            failure=failed_task.error,
            checks=checks,
        )

        reply = await executor.step(instruction=instruction, agent_tools=[], timer=timer, log=log)
        errors = _insert_task(tree, tasks_before, failed_task, reply, check_tools)
        if errors:
            failed_task.error += _REFUSED.format(reply=reply, errors=errors)
            failed_attempts += 1
            if failed_attempts == _MAX_FAILED_ATTEMPTS:
                return PlannerResult(error=f"Error: {failed_attempts} plans in a row were refused, the last one: {errors}")
        else:
            failed_task.status = tasks.TaskStatus.NEW
            failed_task.error = ""

    return PlannerResult()

import copy
import dataclasses
import logging
import uuid

from harness import agent
from harness import project
from harness import session_timer
from harness import tasks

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
description of that task and nothing else."""

_SUMMARY = """\
The goal:
{goal}

Every task is done:
{tree}

Reply with the final message: each deliverable, where it is, and the key results."""


@dataclasses.dataclass(frozen=True)
class PlannerResult:
    plan_diffs: list[tasks.TaskDiff] = dataclasses.field(default_factory=list)
    summary: str = ""
    error: str = ""


def _check_insertion(before: tasks.TaskTree, after: tasks.TaskTree, new_id: str, failed_id: str) -> list[str]:
    errors = after.check()

    other_tasks_before = [task for task in before.tasks if task.id != failed_id]
    other_tasks_after = [task for task in after.tasks if task.id not in (new_id, failed_id)]
    other_edges_before = {(start, end) for start, end in before.edges if end != failed_id}
    other_edges_after = {(start, end) for start, end in after.edges if new_id not in (start, end)}
    if other_tasks_before != other_tasks_after or other_edges_before != other_edges_after:
        errors.append("the rest of the tree changed")

    starts_before = {start for start, end in before.edges if end == failed_id}
    starts_after = {start for start, end in after.edges if end == new_id}
    if starts_before != starts_after or (new_id, failed_id) not in after.edges:
        errors.append("the new task is not between the failed task and the tasks before it")
    return errors


async def plan_work(
    executor: agent.AgentExecutor,
    task_project: project.Project,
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

    plan_diffs: list[tasks.TaskDiff] = []
    failed_tasks = [task for task in tree.tasks if task.status == tasks.TaskStatus.FAILED]
    for failed_task in failed_tasks:
        tasks_before = tree.find_matching_outcomes(failed_task)
        done = "\n\n".join(task.description for task in tasks_before) or "nothing yet"
        instruction = _NEW_NODE.format(
            goal=task_project.goal, done=done, failed=failed_task.description, failure=failed_task.error
        )
        description = await executor.step(instruction=instruction, agent_tools=[], timer=timer, log=log)

        new_uuid = uuid.uuid4()
        new_task = tasks.Task(
            id=f"{new_uuid}",
            description=description,
            assignee=failed_task.assignee,
            prerequisites=failed_task.prerequisites,
            expected_outcomes=[description],
        )
        retried_task = dataclasses.replace(
            failed_task, prerequisites=[description], status=tasks.TaskStatus.NEW, error=""
        )
        insertion = [tasks.AddTaskDiff(new_task), tasks.ChangeTaskDiff(retried_task)]

        new_tree = copy.deepcopy(tree)
        for diff in insertion:
            diff.apply(new_tree)
        errors = _check_insertion(tree, new_tree, new_task.id, failed_task.id)
        if errors:
            return PlannerResult(error=f"The new task '{description}' does not fit the plan: {errors}")
        plan_diffs.extend(insertion)
        tree = new_tree
    return PlannerResult(plan_diffs=plan_diffs)

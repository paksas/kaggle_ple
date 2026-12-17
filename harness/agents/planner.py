import copy
import dataclasses
import logging
from typing import Awaitable, Callable
import uuid

from harness import agent
from harness import project
from harness import session_timer
from harness import tasks
from harness import tools

PLANNER = "planner"

_FAILED = "FAILED:"

_INSTRUCTION = """\
Your role is planner. You manage the task tree; the worker and the validator do the work. \
Do the task you are given, and nothing else.
- Before you change the plan, read the agents' reports with `scratchpad`.
- A task you add says one thing to do: one deliverable or one requirement of the goal. \
Never put two things to do into one task.
- A task you add names the files it is about and how its result can be checked.
- A task's `expected_outcomes` are what it produces; its `prerequisites` are what it needs \
before it can start.
- Each prerequisite of a task is an expected outcome of another task, in the same words. \
Only the first tasks of the plan have no prerequisites.
- Change the plan with `add_task`, `change_task` and `delete_task`.
- Add tasks for the worker only. Every task the worker finishes goes to the validator \
without a task from you.
- If the task cannot be done, start your reply with `FAILED:` and the reason.
"""

# What the agent's turn starts with.
_BRIEFING = """\
{instruction}

The goal:
{goal}

Your task:
{task}"""

_BREAK_DOWN_GOAL = """\
Break the goal down into tasks for the worker. Add one task for each deliverable and \
each requirement of the goal."""

_REPLAN = """\
These tasks failed; the scratchpad has the agents' reports on them:
{failed_tasks}

The task tree:
{tree}

Change or delete each failed task so that the goal still gets done. Replace a task that \
was too large to do in one go with its parts."""

_FIX_PLAN = """\
Your plan does not hold together:
{errors}

The task tree as you left it:
{tree}

Fix it."""

_WRITE_SUMMARY = """\
Every task is done. The task tree:
{tree}

Reply with the summary: each deliverable, where it is, and the key results."""


@dataclasses.dataclass(frozen=True)
class PlannerResult:
    plan_diffs: list[tasks.TaskDiff] = dataclasses.field(default_factory=list)
    summary: str = ""
    error: str = ""


class _PlanEditor:
    """The planner's changes to a copy of the project's task tree, each one a diff."""

    def __init__(self, task_tree: tasks.TaskTree) -> None:
        self._task_tree = copy.deepcopy(task_tree)
        self._diffs: list[tasks.TaskDiff] = []

    @property
    def diffs(self) -> list[tasks.TaskDiff]:
        return self._diffs

    @property
    def tree_text(self) -> str:
        return self._task_tree.serialize()

    def check(self) -> list[str]:
        tree_errors = self._task_tree.check()
        failed_errors = [
            f"task {task.id} failed: change it or delete it"
            for task in self._task_tree.tasks
            if task.status == tasks.TaskStatus.FAILED
        ]
        errors = [*tree_errors, *failed_errors]
        return errors

    async def add_task(
        self,
        role: str,
        description: str,
        prerequisites: list[str],
        expected_outcomes: list[str],
    ) -> str:
        """Add a task to the plan; returns its id.

        Args:
            role: who has to do it, one of the roles your instruction names
            description: what has to be done
            prerequisites: what has to exist before it can start
            expected_outcomes: what it produces
        """
        new_uuid = uuid.uuid4()
        task_id = str(new_uuid)
        task = tasks.Task(
            id=task_id,
            description=description,
            assignee=role,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
        )
        add_diff = tasks.AddTaskDiff(task)
        self._apply(add_diff)
        return task_id

    async def change_task(
        self,
        task_id: str,
        role: str,
        description: str,
        prerequisites: list[str],
        expected_outcomes: list[str],
    ) -> None:
        """Change a task of the plan: it becomes new again, with what you give.

        Args:
            task_id: the task's id
            role: who has to do it, one of the roles your instruction names
            description: what has to be done
            prerequisites: what has to exist before it can start
            expected_outcomes: what it produces
        """
        changed_task = tasks.Task(
            id=task_id,
            description=description,
            assignee=role,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
        )
        change_diff = tasks.ChangeTaskDiff(changed_task)
        self._apply(change_diff)

    async def delete_task(self, task_id: str) -> None:
        """Delete a task from the plan.

        Args:
            task_id: the task's id
        """
        task = self._task_tree.find_by_id(task_id)
        if task is None:
            raise LookupError(f"there is no task {task_id}")
        del_diff = tasks.DelTaskDiff(task_id)
        self._apply(del_diff)

    def _apply(self, diff: tasks.TaskDiff) -> None:
        diff.apply(self._task_tree)
        self._diffs.append(diff)


def _agent_tools(
    task_project: project.Project, plan_editor: _PlanEditor
) -> list[Callable[..., Awaitable[str]]]:
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    add_task = tools.async_method_as_tool(plan_editor.add_task)
    change_task = tools.async_method_as_tool(plan_editor.change_task)
    delete_task = tools.async_method_as_tool(plan_editor.delete_task)
    planner_tools = [read_scratchpad, add_task, change_task, delete_task]
    return planner_tools


async def _plan(
    executor: agent.AgentExecutor,
    planning: str,
    task_project: project.Project,
    timer: session_timer.Timer,
    log: logging.Logger,
) -> PlannerResult:
    """Has the planner change a copy of the task tree until the copy holds together, and returns its changes."""
    plan_editor = _PlanEditor(task_project.task_tree)
    planner_tools = _agent_tools(task_project, plan_editor)
    planner_task = planning
    while timer.has_time_left():
        briefing = _BRIEFING.format(instruction=_INSTRUCTION, goal=task_project.goal, task=planner_task)
        reply = await executor.step(
            instruction=briefing,
            agent_tools=planner_tools,
            timer=timer,
            log=log,
        )
        is_failed = reply.lstrip().startswith(_FAILED)
        if is_failed:
            failed_result = PlannerResult(error=reply)
            return failed_result

        errors = plan_editor.check()
        if not errors:
            planned_result = PlannerResult(plan_diffs=plan_editor.diffs)
            return planned_result

        error_lines = [f"- {error}" for error in errors]
        errors_text = "\n".join(error_lines)
        planner_task = _FIX_PLAN.format(errors=errors_text, tree=plan_editor.tree_text)
    raise TimeoutError("ran out of time")


async def _write_summary(
    executor: agent.AgentExecutor,
    task_project: project.Project,
    timer: session_timer.Timer,
    log: logging.Logger,
) -> PlannerResult:
    """Has the planner write the final message."""
    tree_text = task_project.task_tree.serialize()
    summary_request = _WRITE_SUMMARY.format(tree=tree_text)
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    briefing = _BRIEFING.format(instruction=_INSTRUCTION, goal=task_project.goal, task=summary_request)
    reply = await executor.step(
        instruction=briefing,
        agent_tools=[read_scratchpad],
        timer=timer,
        log=log,
    )
    is_failed = reply.lstrip().startswith(_FAILED)
    if is_failed:
        failed_result = PlannerResult(error=reply)
        return failed_result
    summary_result = PlannerResult(summary=reply)
    return summary_result


async def plan_work(
    executor: agent.AgentExecutor,
    task_project: project.Project,
    timer: session_timer.Timer,
    log: logging.Logger,
) -> PlannerResult:
    """Has the planner plan the goal, plan again around failed tasks, or write the summary once every task is closed."""
    all_tasks = task_project.task_tree.tasks
    failed_tasks = [task for task in all_tasks if task.status == tasks.TaskStatus.FAILED]
    is_every_task_closed = all(task.status == tasks.TaskStatus.CLOSED for task in all_tasks)
    if not all_tasks:
        planner_result = await _plan(executor, _BREAK_DOWN_GOAL, task_project, timer, log)
    elif failed_tasks:
        failed_lines = [f"- task {task.id}: {task.error}" for task in failed_tasks]
        failed_text = "\n".join(failed_lines)
        tree_text = task_project.task_tree.serialize()
        replanning = _REPLAN.format(failed_tasks=failed_text, tree=tree_text)
        planner_result = await _plan(executor, replanning, task_project, timer, log)
    elif is_every_task_closed:
        planner_result = await _write_summary(executor, task_project, timer, log)
    else:
        planner_result = PlannerResult()
    return planner_result

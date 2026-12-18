import asyncio
import contextlib
from typing import Awaitable, Callable, Generator

from eval import taskbridge
from harness import agent
from harness import agents
from harness import logger
from harness import models
from harness import project
from harness import session_timer
from harness import tasks
from harness import tools


class TaskOperator:

    def __init__(self, task: tasks.Task) -> None:
        self._task = task

    @property
    def task(self) -> tasks.Task:
        return self._task

    def success(self):
        self._task.status = tasks.TaskStatus.CLOSED

    def fail(self, error: str):
        self._task.error = error
        self._task.status = tasks.TaskStatus.FAILED


class TaskManager:

    def __init__(self, task_project: project.Project) -> None:
        self._task_project = task_project

    @contextlib.contextmanager
    def get_next_task(self, owner_id: str) -> Generator[TaskOperator, None, None]:
        all_tasks: list[tasks.Task] = self._task_project.task_tree.tasks
        edges: list[tuple[str, str]] = self._task_project.task_tree.edges

        def is_ready(task: tasks.Task) -> bool:
            tasks_before: list[tasks.Task] = [other for other in all_tasks if (other.id, task.id) in edges]
            return (
                task.assignee == owner_id
                and task.status == tasks.TaskStatus.NEW
                and all(task_before.status == tasks.TaskStatus.CLOSED for task_before in tasks_before)
            )

        ready_tasks: list[tasks.Task] = [task for task in all_tasks if is_ready(task)]
        if not ready_tasks:
            raise LookupError(f"no task is ready for the {owner_id}")

        operator = TaskOperator(ready_tasks[0])
        try:
            yield operator
            if operator.task.status != tasks.TaskStatus.FAILED:
                operator.success()
        except taskbridge.Cancelled:
            # The run was stopped: the task is not done, and it did not fail either.
            raise
        except Exception as ex:
            operator.fail(str(ex))


async def harness_loop(
        session: taskbridge.Session,
        task_project: project.Project,
        model: models.ClaudeModel,
    ) -> str:

    task_bash = tools.TaskBash(session)
    filesystem_reader = tools.ReadTaskFilesystem(session)
    filesystem_writer = tools.WriteTaskFilesystem(session)
    task_tools = [
        tools.async_method_as_tool(task_bash.bash),
        tools.async_method_as_tool(filesystem_reader.read_file),
        tools.async_method_as_tool(filesystem_writer.write_file),
    ]

    check_tools: list[Callable[..., Awaitable[str | None]]] = [filesystem_reader.is_file]

    timer = session_timer.Timer(session=session, final_summary_seconds=20)

    executor_pool = agent.ExecutorPool(model=model, size=1)
    executor = executor_pool.executor()

    task_mgr = TaskManager(task_project)

    log_manager = logger.LogManager()
    planner_log = log_manager.new_logger(log_name="planner")
    worker_log = log_manager.new_logger(log_name="worker")
    log_manager.set_iteration_index(task_project.iteration_index)

    while timer.has_time_left():
        task_project.iteration_index += 1
        log_manager.set_iteration_index(task_project.iteration_index)

        planner_result = await agents.plan_work(executor, task_project, check_tools, timer, planner_log)
        if planner_result.error:
            return planner_result.error
        elif planner_result.summary:
            await task_project.finish(planner_result.summary)
            task_project.serialize("project")
            return planner_result.summary
        task_project.serialize("project")

        with task_mgr.get_next_task("worker") as task_operator:
            log_manager.set_task_id(task_operator.task.id)
            worker_result = await agents.do_work(executor, task_operator.task, task_project, task_tools, timer, worker_log)

            if worker_result.error:
                task_operator.fail(worker_result.error)
            else:
                errors = await asyncio.gather(*[o() for o in task_operator.task.expected_outcomes])
                errors_text = "\n".join([e for e in errors if e])
                if errors_text:
                    task_operator.fail(errors_text)
        task_project.serialize("project")

    raise TimeoutError("Run out of time")
    
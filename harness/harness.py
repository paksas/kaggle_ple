import contextlib
from typing import Generator

from eval import taskbridge
from harness import agent
from harness import agents
from harness import logger
from harness import models
from harness import project
from harness import session_timer
from harness import tasks
from harness import tools



def _fail_unplanned_parent(failed_task: tasks.Task, task_project: project.Project) -> tasks.Task | None:
    """Fails the parent the planner made no plan for and returns it; None for a task without a parent."""
    parent_task = task_project.get_task(failed_task.parent_id)
    if parent_task is None:
        return None
    parent_task.status = tasks.TaskStatus.FAILED
    return parent_task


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
        for task in self._task_project.root_task.walk():
            if task.assignee == owner_id and task.status == tasks.TaskStatus.NEW:
                operator = TaskOperator(task)
                try:
                    yield operator
                    operator.success()
                except Exception as ex:
                    operator.fail(str(ex))

    def update_plan(self, plan: list[tasks.Task]) -> None:
        parent_id = plan[0].parent_id
        parent_task = self._task_project.get_task(parent_id)
        if parent_task is None:
            raise LookupError(f"there is no task {parent_id}")

        for part in parent_task.children:
            if part.status == tasks.TaskStatus.NEW:
                part.status = tasks.TaskStatus.FAILED

        for task in plan:
            await self._task_project.add_task(
                role=task.assignee,
                description=task.description,
                prerequisites=task.prerequisites,
                expected_outcomes=task.expected_outcomes,
                parent_id=task.parent_id,
            )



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

    timer = session_timer.Timer(session=session, final_summary_seconds=20)

    executor_pool = agent.ExecutorPool(model=model, size=1)
    executor = executor_pool.executor()

    task_mgr = TaskManager(task_project)

    log_manager = logger.LogManager()
    planner_log = log_manager.new_logger(log_name="planner")
    worker_log = log_manager.new_logger(log_name="worker")
    validator_log = log_manager.new_logger(log_name="validator")
    log_manager.set_iteration_index(task_project.iteration_index)

    while timer.has_time_left():
        task_project.iteration_index += 1
        log_manager.set_iteration_index(task_project.iteration_index)

        with task_mgr.get_next_task("planner") as task_operator:
            planner_result = await agents.plan_work(executor, task_operator.task, task_project, timer, planner_log)
            if planner_result.error:
                task_operator.fail(planner_result.error)
                return planner_result.error
            elif planner_result.summary:
                await task_project.finish(planner_result.summary)
                return planner_result.summary
            else:
                task_mgr.update_plan(planner_result.plan)

        with task_mgr.get_next_task("worker") as task_operator:
            log_manager.set_task_id(task_operator.task.id)
            worker_result = await agents.do_work(executor, task_operator.task, task_project, task_tools, timer, worker_log)

            if worker_result.error:
                task_operator.fail(worker_result.error)
            else:
                validator_result = await agents.check_work(executor, worker_task, worker_result, task_project, task_tools, timer, validator_log)
                if validator_result.error:
                    task_operator.fail(validator_result.error)

    raise TimeoutError("Run out of time")
    
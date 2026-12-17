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
        closed_tasks: list[tasks.Task] = [task for task in all_tasks if task.status == tasks.TaskStatus.CLOSED]

        def is_produced(prerequisite: str) -> bool:
            return any(
                tasks.match_outcome_prerequisite(outcome, prerequisite)
                for closed_task in closed_tasks
                for outcome in closed_task.expected_outcomes
            )

        def is_ready(task: tasks.Task) -> bool:
            return (
                task.assignee == owner_id
                and task.status == tasks.TaskStatus.NEW
                and all(is_produced(prerequisite) for prerequisite in task.prerequisites)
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

    def update_plan(self, plan_diffs: list[tasks.TaskDiff]) -> None:
        for diff in plan_diffs:
            diff.apply(self._task_project.task_tree)
        
        errors = self._task_project.task_tree.check()
        # TODO: at this point we would have to return the errors back to planner,
        # creating a sub-loop inside the top-level harness loop.
        # So it's better to pass the project tree to the planner behavior, 
        # have it produce results, attempt to aplly them to the tree, and then feed
        # any errors back to the agent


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

        planner_result = await agents.plan_work(executor, task_project, timer, planner_log)
        if planner_result.error:
            return planner_result.error
        elif planner_result.summary:
            await task_project.finish(planner_result.summary)
            task_project.serialize("project")
            return planner_result.summary
        else:
            task_mgr.update_plan(planner_result.plan_diffs)
        task_project.serialize("project")

        with task_mgr.get_next_task("worker") as task_operator:
            log_manager.set_task_id(task_operator.task.id)
            worker_result = await agents.do_work(executor, task_operator.task, task_project, task_tools, timer, worker_log)

            if worker_result.error:
                task_operator.fail(worker_result.error)
            else:
                validator_result = await agents.check_work(executor, task_operator.task, worker_result.report, task_project, task_tools, timer, validator_log)
                if validator_result.error:
                    task_operator.fail(validator_result.error)
        task_project.serialize("project")

    raise TimeoutError("Run out of time")
    
from eval import taskbridge
from harness import agent
from harness import agents
from harness import logger
from harness import models
from harness import project
from harness import session_timer
from harness import tools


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

    # The loop runs one behaviour at a time.
    executor_pool = agent.ExecutorPool(model=model, size=1)

    log_manager = logger.LogManager()
    planner_log = log_manager.new_logger(log_name="planner")
    worker_log = log_manager.new_logger(log_name="worker")
    validator_log = log_manager.new_logger(log_name="validator")
    log_manager.set_iteration_index(task_project.iteration_index)

    if not task_project.has_tasks():
        async with executor_pool.executor() as executor:
            await agents.break_down_goal(executor, task_project, timer, planner_log)

    while timer.has_time_left() and not task_project.finished:
        task_project.iteration_index += 1
        log_manager.set_iteration_index(task_project.iteration_index)

        worker_task = task_project.try_take_task("worker")
        if worker_task is None:
            async with executor_pool.executor() as executor:
                await agents.write_summary(executor, task_project, timer, planner_log)
            continue
        else:
            log_manager.set_task_id(worker_task.id)
        
        async with executor_pool.executor() as executor:
            await agents.work(executor, worker_task, task_project, task_tools, timer, worker_log)
        if worker_task.status == project.TaskStatus.OPEN:
            async with executor_pool.executor() as executor:
                await agents.validate(executor, worker_task, task_project, task_tools, timer, validator_log)
        if worker_task.status == project.TaskStatus.OPEN:
            await task_project.close_task(worker_task.id)
            task_project.close_completed_tasks()

        failed_task = worker_task
        while failed_task is not None and failed_task.status == project.TaskStatus.FAILED:
            async with executor_pool.executor() as executor:
                await agents.replan(executor, failed_task, task_project, timer, planner_log)
            failed_task = task_project.try_fail_unplanned_task(failed_task.parent_id)

    if task_project.finished:
        return task_project.summary
    
    raise TimeoutError("Run out of time")

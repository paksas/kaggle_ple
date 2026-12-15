import os
from typing import Awaitable, Callable

from eval import taskbridge
from harness import agent
from harness import logger
from harness import models
from harness import project
from harness import prompts
from harness import session_timer
from harness import tools


MODEL = os.environ.get("MODEL_NAME", "claude-haiku-5-5")
EFFORT = os.environ.get("REASONING_EFFORT", "medium")
MAX_OUTPUT_TOKENS_TEXT = os.environ.get("MAX_OUTPUT_TOKENS", "64000")
MAX_OUTPUT_TOKENS = int(MAX_OUTPUT_TOKENS_TEXT)
CLAUDE = models.ClaudeModel(model=MODEL, effort=EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS)

PLANNER = "planner"
WORKER = "worker"
VALIDATOR = "validator"
ROLES = [PLANNER, WORKER, VALIDATOR]


def new_agents(
    task_tools: list[Callable[..., Awaitable[str]]], task_project: project.Project
) -> dict[str, agent.Agent]:
    """Makes the agent of each role, keyed by its role."""
    read_scratchpad = tools.async_method_as_tool(task_project.scratchpad)
    append_note = tools.async_method_as_tool(task_project.append_note)
    open_file = tools.async_method_as_tool(task_project.open_file)
    del_file = tools.async_method_as_tool(task_project.del_file)
    list_tasks = tools.async_method_as_tool(task_project.tasks)
    add_task = tools.async_method_as_tool(task_project.add_task)
    fail_task = tools.async_method_as_tool(task_project.fail_task)
    finish = tools.async_method_as_tool(task_project.finish)

    planner_tools = [read_scratchpad, list_tasks, add_task, finish]
    work_tools = task_tools + [read_scratchpad, append_note, open_file, del_file, fail_task]

    planner = agent.Agent(
        role=PLANNER, instruction=prompts.PLANNER, agent_tools=planner_tools, model=CLAUDE
    )
    worker = agent.Agent(
        role=WORKER, instruction=prompts.WORKER, agent_tools=work_tools, model=CLAUDE
    )
    validator = agent.Agent(
        role=VALIDATOR, instruction=prompts.VALIDATOR, agent_tools=work_tools, model=CLAUDE
    )
    return {PLANNER: planner, WORKER: worker, VALIDATOR: validator}


async def solve(session: taskbridge.Session, resumed: bool) -> str:
    session_log_dir = logger.root_dir()
    session_logger = logger.new_logger(log_name="session", dir=session_log_dir)
    try:
        return await agent_loop(session, resumed)
    except Exception as e:
        session_logger.exception("Agent loop error: %r",e)
        raise


async def agent_loop(
        session: taskbridge.Session, resumed: bool = False
    ) -> str:

    task_bash = tools.TaskBash(session)
    filesystem_reader = tools.ReadTaskFilesystem(session)
    filesystem_writer = tools.WriteTaskFilesystem(session)
    task_tools = [
        tools.async_method_as_tool(task_bash.bash),
        tools.async_method_as_tool(filesystem_reader.read_file),
        tools.async_method_as_tool(filesystem_writer.write_file),
    ]

    if resumed:
        task_project = project.Project.deserialize("project", roles=ROLES)
    else:
        task_project = project.Project(goal=session.instruction, roles=ROLES)
        task_project.serialize("project")

    timer = session_timer.Timer(session=session, final_summary_seconds=20)

    agents = new_agents(task_tools, task_project)
    planner = agents[PLANNER]
    worker = agents[WORKER]
    validator = agents[VALIDATOR]

    iter_log_dir = logger.iteration_dir(task_project.iteration_index)
    planner_log = logger.new_logger(log_name=PLANNER, dir=iter_log_dir)
    
    if not task_project.has_tasks():
        await planner.step(
            task=prompts.BREAK_DOWN_GOAL, proj=task_project, timer=timer, log=planner_log
        )

    while timer.has_time_left() and not task_project.finished:
        task_project.iteration_index += 1
        iter_log_dir = logger.iteration_dir(task_project.iteration_index)
        worker_task = task_project.try_take_task(WORKER)
        if worker_task is None:
            planner_log = logger.new_logger(log_name=PLANNER, dir=iter_log_dir)
            await planner.step(
                task=prompts.WRITE_SUMMARY, proj=task_project, timer=timer, log=planner_log
            )
            continue

        task_log_dir = logger.task_dir(worker_task.id)
        worker_log = logger.new_logger(log_name=WORKER, dir=task_log_dir)
        await worker.step(
            task=worker_task.description, proj=task_project, timer=timer, log=worker_log
        )
        if worker_task.status == project.TaskStatus.OPEN:
            validation = prompts.VALIDATE_TASK.format(
                description=worker_task.description,
                prerequisites="\n".join([f"- {prerequisite}" for prerequisite in worker_task.prerequisites]),
                expected_outcomes="\n".join([f"- {outcome}" for outcome in worker_task.expected_outcomes]),
            )
            validator_log = logger.new_logger(log_name=VALIDATOR, dir=task_log_dir)
            await validator.step(
                task=validation, proj=task_project, timer=timer, log=validator_log
            )
        if worker_task.status == project.TaskStatus.OPEN:
            await task_project.close_task(worker_task.id)
            task_project.close_completed_tasks()

        failed_task = worker_task
        while failed_task is not None and failed_task.status == project.TaskStatus.FAILED:
            task_project.drop_new_parts(failed_task.parent_id)
            replan = prompts.REPLAN.format(failed_id=failed_task.id, parent_id=failed_task.parent_id)
            planner_log = logger.new_logger(log_name=PLANNER, dir=iter_log_dir)
            await planner.step(task=replan, proj=task_project, timer=timer, log=planner_log)
            failed_task = task_project.try_fail_unplanned_task(failed_task.parent_id)

    if task_project.finished:
        return task_project.summary
    
    raise TimeoutError("Run out of time")

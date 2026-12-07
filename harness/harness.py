import os
import pathlib
from typing import Awaitable, Callable

from eval import taskbridge
from harness import agent
from harness import logger
from harness import models
from harness import project
from harness import prompts
from harness import session_timer
from harness import tools


# The evaluator sets MODEL_NAME (e.g. "claude-opus-5-5") plus ANTHROPIC_BASE_URL
# and ANTHROPIC_API_KEY, which the SDK reads on its own.
MODEL = os.environ.get("MODEL_NAME", "claude-opus-5-5")
EFFORT = os.environ.get("REASONING_EFFORT", "max")  # low | medium | high | xhigh | max
MAX_OUTPUT_TOKENS_TEXT = os.environ.get("MAX_OUTPUT_TOKENS", "64000")
MAX_OUTPUT_TOKENS = int(MAX_OUTPUT_TOKENS_TEXT)
CLAUDE = models.ClaudeModel(model=MODEL, effort=EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS)

# The roles a task can be addressed to; each has one agent.
PLANNER = "planner"
WORKER = "worker"
VALIDATOR = "validator"
CLEANER = "cleaner"
ROLES = [PLANNER, WORKER, VALIDATOR, CLEANER]


def new_agents(agent_tools: list[Callable[..., Awaitable[str]]]) -> dict[str, agent.Agent]:
    """Makes the agent of each role, keyed by its role."""
    planner = agent.Agent(
        role=PLANNER, instruction=prompts.PLANNER, agent_tools=agent_tools, model=CLAUDE
    )
    worker = agent.Agent(
        role=WORKER, instruction=prompts.WORKER, agent_tools=agent_tools, model=CLAUDE
    )
    validator = agent.Agent(
        role=VALIDATOR, instruction=prompts.VALIDATOR, agent_tools=agent_tools, model=CLAUDE
    )
    cleaner = agent.Agent(
        role=CLEANER, instruction=prompts.CLEANER, agent_tools=agent_tools, model=CLAUDE
    )
    return {PLANNER: planner, WORKER: worker, VALIDATOR: validator, CLEANER: cleaner}


async def solve(session: taskbridge.Session) -> str:
    """Runs the session's task with Claude and returns the final message."""
    
    session_logger = logger.new_logger(name="session", task_id="session")
    try:
        return await agent_loop(session)
    except Exception as e:
        session_logger.exception("Agent loop error: %r",e)
        raise


async def agent_loop(
        session: taskbridge.Session
    ) -> str:

    task_bash = tools.TaskBash(session)
    filesystem_reader = tools.ReadTaskFilesystem(session)
    filesystem_writer = tools.WriteTaskFilesystem(session)
    task_tools = [
        tools.async_method_as_tool(task_bash.bash),
        tools.async_method_as_tool(filesystem_reader.read_file),
        tools.async_method_as_tool(filesystem_writer.write_file),
    ]
    task_project = project.Project(goal=session.instruction, roles=ROLES)

    timer = session_timer.Timer(session=session, final_summary_seconds=20)

    agents = new_agents(task_tools)
    planner = agents[PLANNER]
    worker = agents[WORKER]
    validator = agents[VALIDATOR]
    cleaner = agents[CLEANER]

    project_folder = pathlib.Path("runs/project")

    # Breaking the goal down is iteration 0.
    iteration_index = 0
    planner_log = logger.new_iteration_logger(name=PLANNER, iteration_index=iteration_index)
    await planner.step(
        task=prompts.BREAK_DOWN_GOAL, proj=task_project, timer=timer, log=planner_log
    )
    task_project.serialize(project_folder)

    while timer.has_time_left() and not task_project.finished:
        iteration_index += 1
        worker_task = task_project.try_take_task(WORKER)
        if worker_task is not None:
            worker_log = logger.new_task_logger(
                name=WORKER, iteration_index=iteration_index, task_id=worker_task.id
            )
            await worker.step(
                task=worker_task.description, proj=task_project, timer=timer, log=worker_log
            )
            validator_log = logger.new_task_logger(
                name=VALIDATOR, iteration_index=iteration_index, task_id=worker_task.id
            )
            await validator.step(
                task=worker_task.description, proj=task_project, timer=timer, log=validator_log
            )

        cleaner_log = logger.new_iteration_logger(name=CLEANER, iteration_index=iteration_index)
        await cleaner.step(
            task=prompts.DELETE_UNNEEDED_TASKS, proj=task_project, timer=timer, log=cleaner_log
        )
        planner_log = logger.new_iteration_logger(name=PLANNER, iteration_index=iteration_index)
        await planner.step(
            task=prompts.PLAN_NEXT_WORK, proj=task_project, timer=timer, log=planner_log
        )

        task_project.serialize(project_folder)

    if task_project.finished:
        return task_project.summary
    
    raise TimeoutError("Run out of time")

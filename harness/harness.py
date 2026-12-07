import os
import pathlib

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
    task_project = project.Project(goal=session.instruction, roles=[PLANNER, WORKER, VALIDATOR])

    timer = session_timer.Timer(session=session, final_summary_seconds=20)

    planner = agent.Agent(
        role=PLANNER, instruction=prompts.PLANNER, agent_tools=task_tools, model=CLAUDE
    )
    worker = agent.Agent(
        role=WORKER, instruction=prompts.WORKER, agent_tools=task_tools, model=CLAUDE
    )
    validator = agent.Agent(
        role=VALIDATOR, instruction=prompts.VALIDATOR, agent_tools=task_tools, model=CLAUDE
    )

    project_folder = pathlib.Path("runs/project")
    review_tasks = [
        prompts.FLAG_UNNEEDED_TASKS,
        prompts.DELETE_FLAGGED_TASKS,
        prompts.ADD_MISSING_TASKS,
        prompts.FINISH_IF_DONE,
    ]
    
    await task_project.add_task(role=PLANNER, description=prompts.BREAK_DOWN_GOAL)
    await planner.step(proj=task_project, timer=timer)
    task_project.serialize(project_folder)

    while timer.has_time_left() and not task_project.finished:
        worker_task = await worker.step(proj=task_project, timer=timer)
        if worker_task is not None:
            await task_project.add_task(role=VALIDATOR, description=worker_task.description)
            await validator.step(proj=task_project, timer=timer)

        for review_task in review_tasks:
            await task_project.add_task(role=PLANNER, description=review_task)
            await planner.step(proj=task_project, timer=timer)

        task_project.serialize(project_folder)

    if task_project.finished:
        return task_project.summary
    
    raise TimeoutError("Run out of time")

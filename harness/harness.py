
import os

from eval import taskbridge
from harness import agent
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
        role=PLANNER, instruction=prompts.PLANNER, tools=task_tools, model=CLAUDE
    )
    worker = agent.Agent(
        role=WORKER, instruction=prompts.WORKER, tools=task_tools, model=CLAUDE
    )
    validator = agent.Agent(
        role=VALIDATOR, instruction=prompts.VALIDATOR, tools=task_tools, model=CLAUDE
    )
    logger.info("the goal:\n%s", session.instruction)

    while timer.has_time_left() and not task_project.finished:
        if not task_project.has_tasks():
            logger.info("no task is open: the planner gets the review task")
            await task_project.add_task(role=PLANNER, description=prompts.REVIEW_TASK)
        await planner.step(project=task_project, timer=timer)
        await worker.step(project=task_project, timer=timer)
        await validator.step(project=task_project, timer=timer)

    if task_project.finished:
        return task_project.summary
    
    raise TimeoutError("Run out of time")

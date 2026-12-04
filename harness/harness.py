"""Solves one task: the agent loop.

`solve` is what the evaluator's session calls. It gives the model the task and
the tools in tools/, runs each tool call the model asks for and puts the call
and what it returned into the next prompt, until the model replies without
calling a tool. That reply is the final message.
"""

import os

from eval import taskbridge
from harness import agent
from harness import models
from harness import project
from harness import session_timer
from harness import tools


# The evaluator sets MODEL_NAME (e.g. "claude-opus-5-5") plus ANTHROPIC_BASE_URL
# and ANTHROPIC_API_KEY, which the SDK reads on its own.
MODEL = os.environ.get("MODEL_NAME", "claude-opus-5-5")
EFFORT = os.environ.get("REASONING_EFFORT", "max")  # low | medium | high | xhigh | max
MAX_OUTPUT_TOKENS_TEXT = os.environ.get("MAX_OUTPUT_TOKENS", "64000")
MAX_OUTPUT_TOKENS = int(MAX_OUTPUT_TOKENS_TEXT)
CLAUDE = models.ClaudeModel(model=MODEL, effort=EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS)


async def solve(session: taskbridge.Session):
    """Runs the session's task with Claude and returns the final message."""
    task_bash = tools.TaskBash(session)
    filesystem_reader = tools.ReadTaskFilesystem(session)
    filesystem_writer = tools.WriteTaskFilesystem(session)
    task_tools = [task_bash.bash, filesystem_reader.read_file, filesystem_writer.write_file]
    planner = agent.Agent(instruction="", tools=task_tools, model=CLAUDE)
    worker = agent.Agent(instruction="", tools=task_tools, model=CLAUDE)
    verifier = agent.Agent(instruction="", tools=task_tools, model=CLAUDE)

    task_project = project.Project()

    timer = session_timer.Timer(session=session, final_summary_seconds=20)

    while timer.has_time_left():
        planner.step(project=task_project, timer=timer)
        worker.step(project=task_project, timer=timer)
        verifier.step(project=task_project, timer=timer)

    final_response = None # TODO: where do we get the final response from - scratchpad
    return final_response
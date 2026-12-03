"""Solves one task: the agent loop.

`solve` is what the evaluator's session calls. It gives the model the task and
the tools in tools/, runs each tool call the model asks for and puts what it
returned into the next prompt, until the model replies without calling a tool.
That reply is the final message.
"""

import asyncio
import os

from eval import taskbridge
from harness import prompts
from harness import tools
from harness.models import claude

# The evaluator sets MODEL_NAME (e.g. "claude-opus-5-5") plus ANTHROPIC_BASE_URL
# and ANTHROPIC_API_KEY, which the SDK reads on its own.
MODEL = os.environ.get("MODEL_NAME", "claude-opus-5-5")
EFFORT = os.environ.get("REASONING_EFFORT", "max")  # low | medium | high | xhigh | max
MAX_OUTPUT_TOKENS_TEXT = os.environ.get("MAX_OUTPUT_TOKENS", "64000")
MAX_OUTPUT_TOKENS = int(MAX_OUTPUT_TOKENS_TEXT)

WRAP_UP_SEC = 300  # ask for the summary this long before the time limit
MAX_NUDGES = 3  # "continue" prompts in a row before giving up
NO_OUTPUT = "(no output)"

CLAUDE = claude.ClaudeModel(model=MODEL, effort=EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS)


async def solve(session):
    """Runs the session's task with Claude and returns the final message."""
    task = prompts.TASK.format(workdir=session.workdir, instruction=session.instruction)
    task_tools = [
        tools.TaskBash(session),
        tools.ReadTaskFilesystem(session),
        tools.WriteTaskFilesystem(session),
    ]
    transcript = [task]  # the task, then the log of the work so far
    nudges = 0
    asked_to_wrap_up = False

    while True:
        left = session.time_left()  # None when untimed
        wrap_up = left is not None and left < WRAP_UP_SEC
        if wrap_up and not asked_to_wrap_up:
            transcript.append(prompts.WRAP_UP)
            asked_to_wrap_up = True

        prompt = "\n\n".join(transcript)
        offered_tools = [] if wrap_up else task_tools  # in wrap-up the model can only write
        timeout = None if left is None or wrap_up else left - WRAP_UP_SEC
        model_call = CLAUDE.complete(prompt, offered_tools)
        try:
            completion = await asyncio.wait_for(model_call, timeout)
        except asyncio.TimeoutError:
            continue  # the loop now enters wrap-up
        usage = completion.usage
        await session.usage(MODEL, usage.input_tokens, usage.output_tokens, usage.cache_read_tokens)
        if completion.response:
            # The session sends this as the final message if the task is cancelled
            # or fails before `solve` returns.
            session.final_message = completion.response

        if completion.tool_calls:
            nudges = 0
            if completion.response:
                transcript.append(f"You wrote:\n{completion.response}")
            pending_reports = []
            for tool_call in completion.tool_calls:
                pending_report = run(session, tool_call)
                pending_reports.append(pending_report)
            reports = await asyncio.gather(*pending_reports)
            transcript.extend(reports)
            left = session.time_left()
            if left is not None:
                minutes_left = int(left // 60)
                transcript.append(f"[{minutes_left} minutes left]")
            continue

        if completion.response or wrap_up or nudges >= MAX_NUDGES:
            return session.final_message
        nudges += 1
        transcript.append(prompts.CONTINUE_IDLE)


async def run(session, tool_call) -> str:
    """Runs one tool call and returns the log entry that tells the model what it returned.

    A tool that fails is not an error of the task: the model gets to read why.
    """
    name = claude.tool_name(tool_call.func)
    arguments_text = str(tool_call.keywords)
    arguments_start = arguments_text[:200]
    await session.log(f"{name} {arguments_start}")
    try:
        result = await tool_call()
    except (taskbridge.TaskError, LookupError, TypeError, ValueError, OSError) as exc:
        error_name = type(exc).__name__
        result = f"error: {error_name}: {exc}"
    shown_result = result or NO_OUTPUT
    return f"You called {name} with {arguments_text}. It returned:\n{shown_result}"

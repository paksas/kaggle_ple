"""Solves one task: the agent loop.

`solve` is what the evaluator's session calls. It gives the model the task and
the tools in tools/, runs each tool call the model asks for and puts the call
and what it returned into the next prompt, until the model replies without
calling a tool. That reply is the final message.
"""

import os

from harness import tools
from harness.models import claude
from eval import taskbridge


# The evaluator sets MODEL_NAME (e.g. "claude-opus-5-5") plus ANTHROPIC_BASE_URL
# and ANTHROPIC_API_KEY, which the SDK reads on its own.
MODEL = os.environ.get("MODEL_NAME", "claude-opus-5-5")
EFFORT = os.environ.get("REASONING_EFFORT", "max")  # low | medium | high | xhigh | max
MAX_OUTPUT_TOKENS_TEXT = os.environ.get("MAX_OUTPUT_TOKENS", "64000")
MAX_OUTPUT_TOKENS = int(MAX_OUTPUT_TOKENS_TEXT)

NO_OUTPUT = "(no output)"

CLAUDE = claude.ClaudeModel(model=MODEL, effort=EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS)


TASK = """\
You are an expert engineer working on a task inside a Linux container with no \
internet access. Your tools act inside that container, and bash starts in {workdir}.

How to work:
- Read the task and every input file it points to before you start.
- The task is followed by a log of your work so far: what you wrote, and each \
tool call you made with what it returned. Continue from where the log ends.
- Compute with code, not by hand. Check units.
- Write each deliverable exactly where and in the format the task asks, then run \
or reopen it to check it.
- When you are done, reply without calling a tool: a short summary of each \
deliverable, where it is, and the key results.

The task:
{instruction}"""

SECONDS_FOR_FINAL_SUMMARY_CALL = 20


async def solve(session: taskbridge.Session):
    """Runs the session's task with Claude and returns the final message."""
    task = TASK.format(workdir=session.workdir, instruction=session.instruction)
    task_tools = [
        tools.TaskBash(session),
        tools.ReadTaskFilesystem(session),
        tools.WriteTaskFilesystem(session),
    ]
    chat_history = [task]

    seconds_left_or_untimed = session.time_left()
    final_response = None

    while seconds_left_or_untimed is None or seconds_left_or_untimed > SECONDS_FOR_FINAL_SUMMARY_CALL:
        prompt = "\n\n".join(chat_history)
        completion = await CLAUDE.complete(prompt, task_tools)

        usage = completion.usage
        await session.usage(MODEL, usage.input_tokens, usage.output_tokens, usage.cache_read_tokens)

        if completion.tool_calls:
            # tool calling mode - the "agent" is "working"
            chat_history.append(completion.response)
            for tool_call in completion.tool_calls:
                tool_result = await tool_call()
                formatted_tool_call = tools.tool_call_to_str(tool_call)
                chat_history.append(formatted_tool_call)
                chat_history.append(tool_result)

            seconds_left_or_untimed = session.time_left()
        else:
            # no tool calls - that's the sign the "agent" stopped "working" and is ready to "respond"
            final_response = completion.response
            seconds_left_or_untimed = 0

    return final_response
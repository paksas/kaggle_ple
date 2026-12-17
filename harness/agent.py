import asyncio
import logging
from typing import Awaitable, Callable

from harness import models
from harness import project
from harness import session_timer
from harness import tools


# What an agent's turn starts with. The log of the turn follows it.
BRIEFING = """\
{instruction}

The goal:
{goal}

Your task:
{task}"""

# What the turn's log holds for each tool call of the model.
TOOL_TRACE = """\
You called {call}, and it returned:
{result}"""


class AgentExecutor:
    """Runs the agentic loop: the model works on a task with the tools it is given."""

    def __init__(self, model: models.ClaudeModel) -> None:
        self._model = model

    async def step(
        self,
        role: str,
        instruction: str,
        agent_tools: list[Callable[..., Awaitable[str]]],
        task: str,
        proj: project.Project,
        timer: session_timer.Timer,
        log: logging.Logger,
    ) -> str:
        """Works on the task until the model replies without a tool call, and returns the reply."""
        # The ui reads the description of the task from this record.
        log.info("took the task: {description: %s}", task)

        chat_history = [
            BRIEFING.format(
                instruction=instruction,
                goal=proj.goal,
                task=task,
            )
        ]
        log.debug("briefing:\n%s", chat_history[0])

        while timer.has_time_left():
            prompt = "\n\n".join(chat_history)
            completion = await self._model.complete(prompt, agent_tools)

            if completion.tool_calls:
                # tool calling mode - the "agent" is "working"
                log.debug("the model replied:\n%s", completion.response)
                chat_history.append(completion.response)
                for tool_call in completion.tool_calls:
                    formatted_tool_call = tools.tool_call_to_str(tool_call)
                    log.debug("calls %s", formatted_tool_call)
                    tool_result = await tool_call()
                    # The prompt takes text only, and a tool such as add_task returns None.
                    result_text = str(tool_result)
                    log.debug("the tool returned:\n%s", result_text)
                    tool_trace = TOOL_TRACE.format(call=formatted_tool_call, result=result_text)
                    chat_history.append(tool_trace)
            else:
                # no tool calls - that's the sign the "agent" stopped "working" and is ready to "respond"
                proj.serialize("project")
                log.info("finished the task:\n%s", completion.response)
                return completion.response
        log.info("ran out of time on the task: %s", task)
        raise TimeoutError("ran out of time")


class ExecutorPool:
    """Agent executors that the behaviours run on, each lent to one behaviour at a time."""

    def __init__(self, model: models.ClaudeModel, size: int) -> None:
        self._free_executors: asyncio.Queue[AgentExecutor] = asyncio.Queue()
        for _ in range(size):
            executor = AgentExecutor(model)
            self._free_executors.put_nowait(executor)

    def executor(self) -> AgentExecutor:
        """The next executor, in turn."""
        executor = self._free_executors.get_nowait()
        self._free_executors.put_nowait(executor)
        return executor

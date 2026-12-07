import uuid
from typing import Awaitable, Callable

from harness import logger
from harness import models
from harness import project
from harness import session_timer
from harness import tools


# What an agent's turn starts with. The log of the turn follows it.
BRIEFING = """\
{instruction}

The goal:
{goal}

The scratchpad:
{scratchpad}

Your task:
{task}"""


class Agent:
    """Works on the task it is given, following its instruction."""

    def __init__(
        self,
        role: str,
        instruction: str,
        agent_tools: list[Callable[..., Awaitable[str]]],
        model: models.ClaudeModel,
    ) -> None:
        self._role = role
        self._instruction = instruction
        self._tools = agent_tools
        self._model = model

    async def step(self, task: str, proj: project.Project, timer: session_timer.Timer) -> None:
        """Works on the task until the model replies without a tool call or the time runs out."""
        # Every step is logged into a folder of its own, named by this id.
        new_id = uuid.uuid4()
        step_id = str(new_id)
        log = logger.new_logger(name=self._role, task_id=step_id)
        # The ui reads the description of the task from this record.
        log.info("took the task: {description: %s}", task)

        project_tools = [
            tools.async_method_as_tool(proj.scratchpad),
            tools.async_method_as_tool(proj.append_note),
            tools.async_method_as_tool(proj.tasks),
            tools.async_method_as_tool(proj.add_task),
            tools.async_method_as_tool(proj.del_task),
            tools.async_method_as_tool(proj.finish),
        ]
        agent_tools = self._tools + project_tools

        scratchpad = await proj.scratchpad()
        chat_history = [
            BRIEFING.format(
                instruction=self._instruction,
                goal=proj.goal,
                scratchpad=scratchpad,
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
                    chat_history.append(formatted_tool_call)
                    chat_history.append(result_text)
            else:
                # no tool calls - that's the sign the "agent" stopped "working" and is ready to "respond"
                note = f"[{self._role}] {task}\n{completion.response}"
                await proj.append_note(note)
                log.info("finished the task:\n%s", completion.response)
                return
        log.info("ran out of time on the task: %s", task)

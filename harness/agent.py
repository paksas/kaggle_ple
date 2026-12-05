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
    """Takes a task addressed to its role and works on it following its instruction."""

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

    async def step(self, proj: project.Project, timer: session_timer.Timer) -> project.Task | None:
        """Processes a single task and returns it; None if it has no task.
        
        It samples the oldest task assigned to its role from the project.
        """
        task = proj.try_take_task(self._role)
        if task is None:
            return None

        log = logger.new_logger(name=self._role, task_id=task.id)
        log.info("took the task: {%r}", task)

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
                return task
        log.info("ran out of time on the task: %s", task)
        return task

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
        tools: list[Callable[..., Awaitable[str]]],
        model: models.ClaudeModel,
    ) -> None:
        self._role = role
        self._instruction = instruction
        self._tools = tools
        self._model = model

    async def step(self, project: project.Project, timer: session_timer.Timer) -> None:
        """Processes a single task.
        
        It samples the oldest task assigned to its role from the project.
        """
        if not project.has_task(self._role):
            return
        task = project.take_task(self._role)

        project_tools = [
            tools.async_method_as_tool(project.scratchpad),
            tools.async_method_as_tool(project.append_note),
            tools.async_method_as_tool(project.add_task),
            tools.async_method_as_tool(project.del_task),
            tools.async_method_as_tool(project.finish),
        ]
        agent_tools = self._tools + project_tools

        scratchpad = await project.scratchpad()
        chat_history = [
            BRIEFING.format(
                instruction=self._instruction,
                goal=project.goal,
                scratchpad=scratchpad,
                task=task,
            )
        ]

        while timer.has_time_left():
            prompt = "\n\n".join(chat_history)
            completion = await self._model.complete(prompt, agent_tools)

            if completion.tool_calls:
                # tool calling mode - the "agent" is "working"
                chat_history.append(completion.response)
                for tool_call in completion.tool_calls:
                    tool_result = await tool_call()
                    formatted_tool_call = tools.tool_call_to_str(tool_call)
                    chat_history.append(formatted_tool_call)
                    chat_history.append(tool_result)
            else:
                # no tool calls - that's the sign the "agent" stopped "working" and is ready to "respond"
                note = f"[{self._role}] {task}\n{completion.response}"
                await project.append_note(note)
                return

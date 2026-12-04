from typing import Callable

from harness import models
from harness import project
from harness import session_timer
from harness import tools



class Agent:

    def __init__(self, instruction: str, tools: list[Callable], model: models.ClaudeModel) -> None:
        self._chat_history = [instruction]
        self._tools = tools
        self._model = model

    async def step(self, project: project.Project, timer: session_timer.Timer) -> None:
        project_tools = [
            tools.method_as_tool(project.scratchpad),
            tools.method_as_tool(project.add_file),
            tools.method_as_tool(project.del_file),
            tools.method_as_tool(project.add_task),
            tools.method_as_tool(project.del_task),
        ]

        while timer.has_time_left():
            scratchpad = project.scratchpad()
            prompt = "\n\n".join(self._chat_history + [scratchpad])
            completion = await self._model.complete(prompt, self._tools + project_tools)

            if completion.tool_calls:
                # tool calling mode - the "agent" is "working"
                self._chat_history.append(completion.response)
                for tool_call in completion.tool_calls:
                    tool_result = await tool_call()
                    formatted_tool_call = tools.tool_call_to_str(tool_call)
                    self._chat_history.append(formatted_tool_call)
                    self._chat_history.append(tool_result)
            else:
                # no tool calls - that's the sign the "agent" stopped "working" and is ready to "respond"
                project.append_note(completion.response)



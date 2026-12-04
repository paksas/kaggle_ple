import functools
from typing import Awaitable


def tool_call_to_str(tool_call: functools.partial[Awaitable[str]]) -> str:
    tool = tool_call.func
    tool_class = type(tool)
    name = tool_class.__name__
    formatted_arguments = []
    for argument_name, value in tool_call.keywords.items():
        formatted_arguments.append(f"{argument_name}={value!r}")
    arguments_text = ", ".join(formatted_arguments)
    return f"{name}({arguments_text})"
